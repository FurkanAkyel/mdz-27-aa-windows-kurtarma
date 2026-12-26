#!/usr/bin/env python3
"""MDZ-27-AA (soul): DNL aşamasını (1B8E:C004) Windows'ta WinUSB ile sorgular.

  python dnl_gecis.py            yalnız bilgi okur
  python dnl_gecis.py --gecis    bilgi okur, onay alır, bir kez reboot-bootloader gönderir

Betik üç getvar sorgusu ve reboot-bootloader dışında komut göndermez.
Bölümlere yazmaz, silmez, kilit açmaz. Başarısız komutu tekrar denemez.
Ek paket gerekmez; Windows ve Python 3.8+ yeterlidir.
"""
import argparse
import ctypes as c
from ctypes import wintypes as w
import re
import sys
import threading
import time
import uuid

DONANIM = "VID_1B8E&PID_C004"
ADB_GUID = "{F72FE0D4-CBCB-407D-8814-9ED673D0DD6B}"
EP_OUT, EP_IN = 0x01, 0x81
OKUMA_BOYUTU = 64
ON_OKUMA_SN = 0.05
ZAMAN_ASIMI_MS = 3000

KIMLIK = b"getvar:identify"
URUN = b"getvar:product"
SURUM = b"getvar:version-bootloader"
GECIS = b"reboot-bootloader"
IZINLI = (KIMLIK, URUN, SURUM, GECIS)

# OKAY + protokol 06, aşama 0x10 (TPL/U-Boot)
BEKLENEN_KIMLIK = bytes.fromhex("4f4b41590600001000000000")

PTR = c.c_void_p
GECERSIZ = PTR(-1).value


class Hata(Exception):
    pass


def bagla(lib, ad, sonuc, argumanlar):
    fn = getattr(lib, ad)
    fn.restype, fn.argtypes = sonuc, argumanlar
    return fn


def kayitli_guidler():
    """Sürücünün bu bilgisayarda kaydettiği arayüz GUID'lerini okur.

    Zadig her kurulumda farklı bir GUID üretebildiği için sabit yazılmaz.
    """
    import winreg

    guidler = []
    kok = r"SYSTEM\CurrentControlSet\Enum\USB" + "\\" + DONANIM
    try:
        anahtar = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, kok)
    except OSError:
        return guidler
    with anahtar:
        for i in range(winreg.QueryInfoKey(anahtar)[0]):
            ornek = winreg.EnumKey(anahtar, i)
            try:
                with winreg.OpenKey(anahtar, ornek + r"\Device Parameters") as p:
                    for ad in ("DeviceInterfaceGUIDs", "DeviceInterfaceGUID"):
                        try:
                            deger = winreg.QueryValueEx(p, ad)[0]
                        except OSError:
                            continue
                        guidler += [deger] if isinstance(deger, str) else deger
            except OSError:
                continue
    return guidler


class GUID(c.Structure):
    _fields_ = [("veri", c.c_ubyte * 16)]


class ArayuzVerisi(c.Structure):
    _fields_ = [("cbSize", w.DWORD), ("guid", GUID),
                ("flags", w.DWORD), ("reserved", c.c_size_t)]


def cihaz_yollari(ek_guid=None):
    """Şu an takılı DNL cihazlarının WinUSB yollarını döndürür."""
    setup = c.WinDLL("setupapi", use_last_error=True)
    liste_al = bagla(setup, "SetupDiGetClassDevsW", PTR,
                     [c.POINTER(GUID), w.LPCWSTR, PTR, w.DWORD])
    sirala = bagla(setup, "SetupDiEnumDeviceInterfaces", w.BOOL,
                   [PTR, PTR, c.POINTER(GUID), w.DWORD, c.POINTER(ArayuzVerisi)])
    ayrinti = bagla(setup, "SetupDiGetDeviceInterfaceDetailW", w.BOOL,
                    [PTR, c.POINTER(ArayuzVerisi), PTR, w.DWORD, c.POINTER(w.DWORD), PTR])
    birak = bagla(setup, "SetupDiDestroyDeviceInfoList", w.BOOL, [PTR])

    yollar = {}
    adaylar = ([ek_guid] if ek_guid else []) + kayitli_guidler() + [ADB_GUID]
    for metin in dict.fromkeys(g.upper() for g in adaylar):
        guid = GUID((c.c_ubyte * 16).from_buffer_copy(uuid.UUID(metin).bytes_le))
        bilgi = liste_al(c.byref(guid), None, None, 0x12)  # PRESENT | DEVICEINTERFACE
        if bilgi == GECERSIZ:
            continue
        try:
            sira = 0
            while True:
                veri = ArayuzVerisi()
                veri.cbSize = c.sizeof(veri)
                if not sirala(bilgi, None, c.byref(guid), sira, c.byref(veri)):
                    break
                sira += 1
                gereken = w.DWORD()
                ayrinti(bilgi, c.byref(veri), None, 0, c.byref(gereken), None)
                if not gereken.value:
                    continue
                tampon = c.create_string_buffer(gereken.value)
                c.cast(tampon, c.POINTER(w.DWORD))[0] = 8 if c.sizeof(PTR) == 8 else 6
                if ayrinti(bilgi, c.byref(veri), tampon, gereken.value, None, None):
                    yol = c.wstring_at(c.addressof(tampon) + 4)
                    if DONANIM.lower() in yol.lower():
                        # Aynı cihaz iki GUID altında görünebilir; GUID'siz kısımla ayırt et.
                        yollar.setdefault(yol.lower().rsplit("#", 1)[0], yol)
        finally:
            birak(bilgi)
    return list(yollar.values())


def taze_baglanti_bekle(sure, ek_guid=None):
    """Cihazın yokken takılmasını bekler ve yolunu hemen döndürür."""
    yollar = cihaz_yollari(ek_guid)
    if yollar:
        print("Cihaz şu an takılı. Kabloyu çıkar, 10 saniye bekle, yeniden tak.")
    else:
        print("Cihaz bekleniyor. Stick'i USB ile bilgisayara tak.")
    yok_goruldu = not yollar
    bitis = time.monotonic() + sure
    while time.monotonic() < bitis:
        yollar = cihaz_yollari(ek_guid)
        if not yollar:
            yok_goruldu = True
        elif yok_goruldu:
            if len(yollar) > 1:
                raise Hata("Birden fazla DNL cihazı takılı. Yalnız birini bırak.")
            return yollar[0]
        time.sleep(0.1)
    raise Hata(f"{sure} saniye içinde taze bağlantı görülmedi. "
               "Aygıt Yöneticisi'nde sürücüyü kontrol et (README, 1. adım).")


class Baglanti:
    """WinUSB bağlantısı. Okumayı, komutu göndermeden önce başlatır."""

    def __init__(self, yol):
        kernel = c.WinDLL("kernel32", use_last_error=True)
        usb = c.WinDLL("winusb", use_last_error=True)
        ac = bagla(kernel, "CreateFileW", PTR,
                   [w.LPCWSTR, w.DWORD, w.DWORD, PTR, w.DWORD, w.DWORD, PTR])
        self._kapat = bagla(kernel, "CloseHandle", w.BOOL, [PTR])
        baslat = bagla(usb, "WinUsb_Initialize", w.BOOL, [PTR, c.POINTER(PTR)])
        self._birak = bagla(usb, "WinUsb_Free", w.BOOL, [PTR])
        ayarla = bagla(usb, "WinUsb_SetPipePolicy", w.BOOL,
                       [PTR, c.c_ubyte, w.ULONG, w.ULONG, PTR])
        boru = [PTR, c.c_ubyte, PTR, w.ULONG, c.POINTER(w.ULONG), PTR]
        self._oku = bagla(usb, "WinUsb_ReadPipe", w.BOOL, boru)
        self._yaz = bagla(usb, "WinUsb_WritePipe", w.BOOL, boru)

        self._arayuz = PTR()
        # GENERIC_READ|WRITE, paylaşımlı, OPEN_EXISTING, FILE_FLAG_OVERLAPPED
        self._tutamac = ac(yol, 0xC0000000, 3, None, 3, 0x40000000, None)
        if self._tutamac == GECERSIZ:
            raise Hata(f"Cihaz açılamadı: {c.WinError(c.get_last_error())}")
        try:
            if not baslat(self._tutamac, c.byref(self._arayuz)):
                raise Hata(f"WinUSB başlatılamadı: {c.WinError(c.get_last_error())}")
            for uc in (EP_OUT, EP_IN):
                sure = w.ULONG(ZAMAN_ASIMI_MS)
                if not ayarla(self._arayuz, uc, 3, c.sizeof(sure), c.byref(sure)):
                    raise Hata("USB zaman aşımı ayarlanamadı")
            kisa_paketi_yoksay = c.c_ubyte(0)
            if not ayarla(self._arayuz, EP_IN, 4, 1, c.byref(kisa_paketi_yoksay)):
                raise Hata("USB okuma ayarı yapılamadı")
        except Exception:
            self.kapat()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.kapat()

    def kapat(self):
        if self._arayuz.value:
            self._birak(self._arayuz)
            self._arayuz = PTR()
        if self._tutamac not in (None, GECERSIZ):
            self._kapat(self._tutamac)
            self._tutamac = None

    def gonder(self, komut):
        if komut not in IZINLI:
            raise Hata("İzin verilmeyen komut")
        sonuc, basladi = [], threading.Event()

        def oku():
            tampon, adet = c.create_string_buffer(OKUMA_BOYUTU), w.ULONG()
            basladi.set()
            tamam = bool(self._oku(self._arayuz, EP_IN, tampon, OKUMA_BOYUTU,
                                   c.byref(adet), None))
            hata = 0 if tamam else c.get_last_error()
            sonuc.append((tamam, tampon.raw[:adet.value], hata))

        okuyucu = threading.Thread(target=oku, daemon=True)
        okuyucu.start()
        basladi.wait(1)
        time.sleep(ON_OKUMA_SN)

        veri, adet = c.create_string_buffer(komut), w.ULONG()
        yazildi = bool(self._yaz(self._arayuz, EP_OUT, veri, len(komut),
                                 c.byref(adet), None))
        yazma_hatasi = 0 if yazildi else c.get_last_error()
        okuyucu.join(ZAMAN_ASIMI_MS / 1000 + 1)

        ad = komut.decode()
        if not yazildi or adet.value != len(komut):
            raise Hata(f"{ad}: komut gönderilemedi (Windows hatası {yazma_hatasi})")
        if not sonuc or not sonuc[0][0] or not sonuc[0][1]:
            kod = sonuc[0][2] if sonuc else "yok"
            raise Hata(f"{ad}: cihaz yanıt vermedi (Windows hatası {kod})")
        return sonuc[0][1]


def metin(yanit):
    if not yanit.startswith(b"OKAY"):
        raise Hata(f"Beklenmeyen yanıt: {yanit!r}")
    return yanit[4:].rstrip(b"\0").decode("ascii", "replace")


def calistir(baglanti, gecis, onay_al=input):
    kimlik = baglanti.gonder(KIMLIK)
    print("Kimlik :", kimlik.hex(" "))
    if kimlik != BEKLENEN_KIMLIK:
        raise Hata("Kimlik yanıtı bu rehberdeki cihazla aynı değil. Devam edilmedi.")
    urun = metin(baglanti.gonder(URUN))
    print("Ürün   :", urun)
    if urun != "amlogic":
        raise Hata("Ürün 'amlogic' değil. Devam edilmedi.")
    print("Sürüm  :", metin(baglanti.gonder(SURUM)))

    if not gecis:
        print("\nİlk aşamayla iletişim çalışıyor. İkinci aşamaya geçmek için --gecis kullan.")
        return
    print("\nCihaz ikinci fastboot aşamasına yeniden başlatılacak. Bölümlere yazılmaz.")
    if onay_al("Devam etmek için EVET yaz: ").strip() != "EVET":
        print("Vazgeçildi. Geçiş komutu gönderilmedi.")
        return
    try:
        metin(baglanti.gonder(GECIS))
    except Hata as e:
        raise Hata(f"{e}\nGeçişin sonucu belirsiz. Komutu tekrarlamadan önce "
                   "Aygıt Yöneticisi'nde cihazın kimliğine bak.")
    print("Cihaz OKAY dedi. Yaklaşık 20 saniye içinde 18D1:4EE7 olarak görünmesi beklenir.")


def main():
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gecis", action="store_true",
                    help="onaydan sonra bir kez reboot-bootloader gönder")
    ap.add_argument("--sure", type=int, default=60, metavar="SN",
                    help="taze bağlantı için bekleme süresi (varsayılan 60)")
    ap.add_argument("--guid", help="sürücünün arayüz GUID'i; otomatik bulunamazsa kullan")
    args = ap.parse_args()
    if sys.platform != "win32":
        ap.error("Bu betik yalnız Windows'ta çalışır.")
    if args.guid and not re.fullmatch(r"\{?[0-9A-Fa-f-]{36}\}?", args.guid):
        ap.error("GUID biçimi geçersiz.")
    try:
        yol = taze_baglanti_bekle(args.sure, args.guid)
        with Baglanti(yol) as baglanti:
            calistir(baglanti, args.gecis)
    except Hata as e:
        print(f"\nDURDU: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nİptal edildi.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
