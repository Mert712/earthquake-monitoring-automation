"""Küresel Deprem İzleme ve Risk Sınıflandırma Otomasyonu ana giriş noktası."""

from pathlib import Path
from sys import stdout

from api_istemcisi import UsgsDepremIstemcisi
from hata_yonetimi import DepremOtomasyonHatasi, VeriDogrulamaHatasi
from raporlayici import DepremRaporlayici


def konsol_kodlamasini_guvene_al() -> None:
    """Uluslararası yer adlarındaki özel karakterlerin konsolda çökmesini önler."""
    if hasattr(stdout, "reconfigure"):
        try:
            stdout.reconfigure(errors="replace")
        except (OSError, ValueError):
            pass


def _buyukluk_dogrula(ham: str) -> float:
    """Minimum büyüklük girdisini sayısal ve aralık olarak doğrular."""
    if not ham:
        return 4.0
    try:
        deger = float(ham.replace(",", "."))
    except ValueError as hata:
        raise VeriDogrulamaHatasi(
            f"'{ham}' geçerli bir sayı değil.",
            hata_kodu="VERI-001",
        ) from hata
    if not (0.0 <= deger <= 10.0):
        raise VeriDogrulamaHatasi(
            "Büyüklük 0.0 ile 10.0 arasında olmalıdır.",
            hata_kodu="VERI-002",
        )
    return deger


def _adet_dogrula(ham: str) -> int:
    """Çekilecek kayıt sayısı girdisini tam sayı ve aralık olarak doğrular."""
    if not ham:
        return 15
    try:
        deger = int(ham)
    except ValueError as hata:
        raise VeriDogrulamaHatasi(
            f"'{ham}' geçerli bir tam sayı değil.",
            hata_kodu="VERI-003",
        ) from hata
    if not (1 <= deger <= 200):
        raise VeriDogrulamaHatasi(
            "Kayıt adedi 1 ile 200 arasında olmalıdır.",
            hata_kodu="VERI-004",
        )
    return deger


def _bolge_dogrula(ham: str) -> str:
    """Bölge/ülke adına sayı veya geçersiz karakter girilmesini engeller."""
    if not ham:
        return ""
    if any(karakter.isdigit() for karakter in ham):
        raise VeriDogrulamaHatasi(
            f"Bölge/ülke adı sayı içeremez ('{ham}').",
            hata_kodu="BOLGE-001",
        )
    if not all(karakter.isalpha() or karakter in " -'" for karakter in ham):
        raise VeriDogrulamaHatasi(
            f"Bölge/ülke adı yalnızca harf içermelidir ('{ham}').",
            hata_kodu="BOLGE-002",
        )
    return ham


def gecerli_girdi_al(soru: str, dogrulayici):
    """Geçerli değer girilene kadar try-except ile hata kodu gösterip tekrar sorar."""
    while True:
        ham = input(soru).strip()
        try:
            return dogrulayici(ham)
        except VeriDogrulamaHatasi as hata:
            print(f"[HATA {hata.hata_kodu}] {hata} Lütfen tekrar deneyin.\n")


def calistir() -> None:
    """Kullanıcıdan ölçütleri alır, API'den veri çeker ve raporları üretir."""
    konsol_kodlamasini_guvene_al()
    print("=" * 60)
    print("  KÜRESEL DEPREM İZLEME VE RİSK SINIFLANDIRMA OTOMASYONU")
    print("=" * 60)

    try:
        min_buyukluk = gecerli_girdi_al(
            "Minimum deprem büyüklüğü [varsayılan 4.0]: ",
            _buyukluk_dogrula,
        )
        adet = gecerli_girdi_al(
            "Çekilecek maksimum kayıt sayısı [varsayılan 15]: ",
            _adet_dogrula,
        )
        istemci = UsgsDepremIstemcisi(zaman_asimi=10)
        while True:
            bolge = gecerli_girdi_al(
                "Bölge/ülke filtresi (örn. Türkiye, Japan, Indonesia, boş=Tümü): ",
                _bolge_dogrula,
            )

            print("\n[1/3] USGS API'sinden güncel veriler çekiliyor...")
            try:
                depremler = istemci.depremleri_getir(
                    min_buyukluk=min_buyukluk,
                    adet=adet,
                    bolge_filtresi=bolge,
                )
                break
            except VeriDogrulamaHatasi as hata:
                print(f"[HATA {hata.hata_kodu}] {hata} Lütfen başka bir bölge girin.\n")

        print(f"[2/3] {len(depremler)} adet deprem nesnesi oluşturuldu ve sınıflandırıldı.")
        if istemci.son_atlanan_kayit_sayisi > 0:
            print(f"      (Eksik verili {istemci.son_atlanan_kayit_sayisi} kayıt güvenle atlandı.)")

        for deprem in depremler[:5]:
            print(f"      - {deprem.ozet_satiri()}")
        if len(depremler) > 5:
            print(f"      ... ve {len(depremler) - 5} kayıt daha.")

        cikti_klasoru = Path(__file__).resolve().parent / "cikti_raporlari"
        raporlayici = DepremRaporlayici(cikti_dizini=cikti_klasoru)
        sonuc = raporlayici.raporla(
            depremler=depremler,
            filtre_bilgisi=bolge if bolge else "Tüm Dünya",
        )

        print("\n[3/3] Otomasyon tamamlandı!")
        print(f"      Arşivlenen eski özet sayısı : {sonuc['arsivlenen_adet']}")
        print(f"      Yeni özet raporu            : {sonuc['ozet_yolu']}")
        for csv_yolu in sonuc["csv_yollari"]:
            print(f"      Risk CSV dosyası            : {csv_yolu}")

    except DepremOtomasyonHatasi as hata:
        print(f"\n[HATA {hata.hata_kodu}] İşlem tamamlanamadı: {hata}")
    except (KeyboardInterrupt, EOFError):
        print("\n[BİLGİ] İşlem kullanıcı tarafından sonlandırıldı.")
    except Exception as beklenmeyen:
        print(f"\n[BEKLENMEYEN HATA] {beklenmeyen}")


if __name__ == "__main__":
    calistir()
