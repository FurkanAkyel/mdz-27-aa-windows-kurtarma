# Mi logosunda kalan Xiaomi TV Stick 4K'yı Windows'tan kurtarma

**Model: MDZ-27-AA (`soul`).** Kasayı açmadan, USB kablosuyla Android 14'ü yeniden yükleme rehberi.

Bu yöntemle Mi logosunda kalan bir stick yeniden açıldı. Rehber o kurtarmanın kayıtlarından yazıldı.

> [!WARNING]
> - **Cihazdaki bütün veriler silinir.**
> - **Bootloader kilidi açık kalır.** Netflix gibi DRM kullanan uygulamalar bundan etkilenebilir.
> - **Tek cihazda denendi.** Başka model veya sürümde sonuç bilinmiyor. Yanlış imaj cihazı daha kötü duruma sokabilir.

## Bu rehber sana uygun mu?

| Kontrol | Olması gereken |
| --- | --- |
| Model numarası | `MDZ-27-AA` |
| Belirti | Mi logosunda kalıyor, Android açılmıyor |
| Bilgisayara takınca donanım kimliği | `USB\VID_1B8E&PID_C004` |
| 3. adımdaki bootloader sürümü | `01.01.260610.084506` |

Donanım kimliği Aygıt Yöneticisi'nde, cihazın **Özellikler > Ayrıntılar > Donanım Kimlikleri** bölümünde yazar.

## Nasıl çalışıyor?

Cihazın iki ayrı fastboot aşaması var. Yazma işlemi ikincisinde yapılıyor.

| | 1. aşama (DNL) | 2. aşama (bootloader) |
| --- | --- | --- |
| USB kimliği | `1B8E:C004` | `18D1:4EE7` |
| `product` | `amlogic` | `soul` |
| `version-bootloader` | `0.1` | `01.01.260610.084506` |
| Bu rehberdeki araç | [`dnl_gecis.py`](dnl_gecis.py) | Google fastboot |

Bizde Windows ilk aşamayı görüyordu ama komutlar zaman aşımına uğruyordu. Yanıt almak için **okumayı komuttan önce başlatmak** gerekti. `dnl_gecis.py` aynı sırayı kullanarak cihazı ikinci aşamaya geçirmek için yazıldı.

> [!NOTE]
> **`dnl_gecis.py` bizim kurtarmada kullanılan dosyanın kendisi değil.** Kurtarmada, o cihaza özel sabitler içeren iki ayrı betik kullandık. Bu dosya onların başka bilgisayarlarda da çalışması için birleştirilmiş hâli. USB aktarım sırası ve geçiş komutu aynı, ama bu sürüm henüz gerçek cihazda denenmedi.

## Gerekenler

- Windows bilgisayar ve veri taşıyan bir USB kablosu
- [Python](https://www.python.org/downloads/windows/) 3.8 veya üstü
- [Zadig](https://zadig.akeo.ie/), ilk aşamanın sürücüsü için
- [Google USB Driver](https://developer.android.com/studio/run/win-usb), ikinci aşamanın sürücüsü için
- [Google Platform-Tools](https://developer.android.com/tools/releases/platform-tools) (37.0.1 ile denendi)
- [Android 14 `26.6.10` paketi](https://github.com/RodrigoDeveloperX/xiaomi-mi-tv-stick-4k-mdz-27-aa-recovery/releases/tag/v2.0-firmware-a14-26.6.10) (yaklaşık 990 MB, `.7z`)
- Bu depodaki `dnl_gecis.py`

Paket Xiaomi'nin sitesinden değil, topluluk aynasından geliyor. İndirdikten sonra özetini kontrol et:

```powershell
Get-FileHash .\mi-tv-stick-4k_14_26.6.10_91_MDZ-27-AA.7z -Algorithm SHA256
```

```text
6300f49e9e15ba50e4b6bc9ea7f3243b80178c122b08a440a5e144b8ea6f6711
```

Değer farklıysa dosyayı kullanma. Aynıysa arşivi aç. İçindeki `go.cmd` dosyasını **çalıştırma**: bootloader'a da yazıyor ve cihazı yeniden kilitliyor. Bu rehber ikisini de yapmıyor.

## 1. İlk aşamanın sürücüsünü kur

1. Stick'i USB ile bilgisayara tak. Aygıt Yöneticisi'nde `DNL` adıyla görünmesi beklenir.
2. Zadig'i aç, **Options > List All Devices** seçeneğini işaretle.
3. Listeden USB kimliği `1B8E C004` olan cihazı seç. Başka bir cihazı seçersen onun sürücüsü değişir.
4. Hedef sürücü olarak **WinUSB** seçip kur.

## 2. İkinci aşamaya geç

Önce iletişimi dene. Bu komut yalnız bilgi okur:

```powershell
python .\dnl_gecis.py
```

Betik isteyince kabloyu çıkar, 10 saniye bekle ve yeniden tak. Beklenen çıktı:

```text
Kimlik : 4f 4b 41 59 06 00 00 10 00 00 00 00
Ürün   : amlogic
Sürüm  : 0.1
```

Aynı sonucu aldıysan geçişi başlat. Betik kabloyu yine çıkarıp takmanı ister, sonra onay sorar:

```powershell
python .\dnl_gecis.py --gecis
```

Cihaz bizde yaklaşık 19 saniye sonra `18D1:4EE7` olarak geri geldi. Windows sürücü eksik derse (Kod 28) Google USB Driver'ı aç ve klasöründe, yönetici olarak açılmış PowerShell'de şunu çalıştır:

```powershell
pnputil /add-driver .\android_winusb.inf /install
```

## 3. Doğru cihaz ve sürüm olduğunu doğrula

PowerShell'i Platform-Tools klasöründe aç:

```powershell
.\fastboot.exe devices -l
.\fastboot.exe getvar product
.\fastboot.exe getvar version-bootloader
.\fastboot.exe getvar is-userspace
.\fastboot.exe getvar current-slot
.\fastboot.exe getvar partition-size:super
```

| Sorgu | Beklenen |
| --- | --- |
| `devices -l` | Listede yalnız bir cihaz |
| `product` | `soul` |
| `version-bootloader` | `01.01.260610.084506` |
| `is-userspace` | `no` |
| `current-slot` | Bizde `b`. Seninkini not al. |
| `partition-size:super` | `0x70800000` (başında sıfırlar olabilir) |

**Slot dışındaki değerlerden biri farklıysa burada dur.** Buraya kadar cihazın bölümlerine hiçbir şey yazılmadı.

## 4. Android 14'ü yaz

> [!CAUTION]
> Verilerin bu adımda silinir. İşlem bitene kadar kabloyu çıkarma. Komutları tek tek çalıştır ve `FAILED` görürsen sonrakine geçme.

Önce arşivden çıkan `images` klasörünün yolunu yaz:

```powershell
$img = "C:\tam\yol\images"
```

Kilidi aç ve `unlocked: yes` yanıtını gör:

```powershell
.\fastboot.exe flashing unlock
.\fastboot.exe getvar unlocked
```

İmajları yaz:

```powershell
.\fastboot.exe --slot all flash dtbo "$img\dtbo.img"
.\fastboot.exe --slot all flash oem "$img\oem.img"
.\fastboot.exe --slot all flash odm_ext "$img\odm_ext.img"
.\fastboot.exe --slot all flash vbmeta "$img\vbmeta.img"
.\fastboot.exe --slot all flash vbmeta_system "$img\vbmeta_system.img"
.\fastboot.exe --slot all flash vendor_boot "$img\vendor_boot.img"
.\fastboot.exe --slot all flash boot "$img\boot.img"
.\fastboot.exe -S 128M flash super "$img\super.img"
```

`super` bizde 11 parça halinde yaklaşık 2 dakikada yazıldı. Başta çıkan `Invalid sparse file format at header magic` satırı bizde yazmayı engellemedi. Önemli olan her parçanın `OKAY` ile bitmesi.

Etkin slotu yeniden işaretle, verileri sıfırla ve cihazı başlat. Bizde slot `b` idi. 3. adımda `a` gördüysen komuttaki harfi değiştir; `a` slotunu biz denemedik.

```powershell
.\fastboot.exe set_active b
.\fastboot.exe -w
.\fastboot.exe reboot
```

`-w` sırasında `cache` bölümünün bulunamadığı yazabilir. Bizde sorun olmadı.

## 5. İlk açılış

Stick'i bilgisayardan çıkar, kendi adaptörü ve HDMI ile televizyona bağla. İlk açılış uzun sürebilir; [kaynak rehber](https://github.com/RodrigoDeveloperX/xiaomi-mi-tv-stick-4k-mdz-27-aa-recovery/blob/main/docs/android-14-recovery.md) 10 dakikaya kadar beklemeyi öneriyor.

## Takılırsan

| Sorun | Ne yapmalı? |
| --- | --- |
| Betik cihazı görmüyor | Aygıt Yöneticisi'nde `1B8E:C004` ve WinUSB sürücüsünü kontrol et. Başka kablo ve port dene. |
| `cihaz yanıt vermedi (Windows hatası 121)` | Zaman aşımı. Kabloyu çıkar, 10 saniye bekle, betiği baştan çalıştır. Bizde de her deneme tutmadı. |
| `--gecis` sonrası sonuç belirsiz | Komutu hemen tekrarlama. Önce Aygıt Yöneticisi'nde kimliğin `18D1:4EE7` olup olmadığına bak. |
| `fastboot devices` boş | Kimlik `1B8E:C004` ise hâlâ ilk aşamadasın. `18D1:4EE7` ise Google USB Driver'ı kur. |
| Yazarken `FAILED` | Dur. Hata satırını ve son komutu kaydet, başka paket deneme. |

Issue açarken komut çıktısındaki seri numaranı sil.

<details>
<summary><b>Teknik ayrıntılar ve doğrulamanın sınırları</b></summary>

### USB aktarımı

- Uç noktalar: Bulk OUT `0x01`, Bulk IN `0x81`.
- Önce komutu gönderip sonra okuduğumuz denemelerde yanıt alamadık. 64 baytlık okumayı başlatıp yaklaşık 50 ms sonra `getvar:identify` gönderince 12 baytlık yanıt geldi.
- Aynı sıralama PyUSB/libusb ile de çalıştı, yani sorun yalnız kütüphane seçimi değildi. 512 baytlık okuma bazı denemelerde çalıştı, bazılarında çalışmadı.
- Okumayı önce başlatmak her bağlantıda yetmedi. Tutarlı sonuç, betiği önceden bekletip cihaz takılır takılmaz sorgu gönderince geldi. Zamanlamanın, sorgu sırasının ve okuma boyutunun etkisi ayrı ayrı sınanmadı.
- Zadig'in kaydettiği arayüz GUID'i fastboot'un aradığından farklıydı. Standart fastboot bu yüzden ilk aşamayı listelemedi.

### Firmware

- Paketteki imajlar aynı sürümün (`V816.0.26.6.10.UZFAATK`) Google OTA manifestindeki 16 bölümle karşılaştırıldı ve içerikler eşleşti. `vbmeta` ve `vbmeta_system` dosyalarında ek olarak yalnız sıfır dolgu vardı.
- Bootloader sürümü pakete uyduğu için bootloader bölümüne yazılmadı. Critical unlock, yeniden kilitleme ve FastbootD kullanılmadı.

### Bilinmeyenler

- Açılış arızasının kök nedeni ve depolamanın (eMMC) sağlığı belirlenmedi.
- Yazılan bölümler cihazdan geri okunup doğrulanmadı. Başarı ölçütü fastboot yanıtları ve cihazın açılması.

</details>

## Kaynak ve teşekkür

İki fastboot aşamasını ve Android 14 kurtarmasını ilk belgeleyen [RodrigoDeveloperX](https://github.com/RodrigoDeveloperX/xiaomi-mi-tv-stick-4k-mdz-27-aa-recovery). Firmware paketi de onun aynasından alındı. Bu depo Türkçe anlatımı, Windows'ta ilk aşamanın yanıt vermediği durumun çözümünü ve bootloader'a yazmadan tamamlanan kurtarmayı ekliyor.
