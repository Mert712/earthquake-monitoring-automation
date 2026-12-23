"""Deprem kayıtlarını ve risk sınıflarını temsil eden OOP modelleri."""

from datetime import datetime, timezone

from hata_yonetimi import VeriDogrulamaHatasi


class DepremKaydi:
    """Tek bir deprem olayını temsil eden temel (ana) sınıf."""

    def __init__(
        self,
        yer: str,
        buyukluk: float,
        zaman_ms: int,
        derinlik_km: float,
        enlem: float,
        boylam: float,
        tsunami_uyarisi: bool = False,
        detay_url: str = "",
    ) -> None:
        if not isinstance(yer, str) or not yer.strip():
            raise VeriDogrulamaHatasi("Deprem konum bilgisi boş olamaz.")

        try:
            sayisal_buyukluk = float(buyukluk)
        except (TypeError, ValueError) as hata:
            raise VeriDogrulamaHatasi(f"Geçersiz deprem büyüklüğü: {buyukluk}") from hata

        if not (0.0 <= sayisal_buyukluk <= 10.0):
            raise VeriDogrulamaHatasi(
                f"Deprem büyüklüğü 0.0 ile 10.0 arasında olmalıdır (gelen: {sayisal_buyukluk})."
            )

        self.yer = yer.strip()
        self.buyukluk = round(sayisal_buyukluk, 2)
        self.derinlik_km = round(float(derinlik_km), 2)
        self.enlem = round(float(enlem), 4)
        self.boylam = round(float(boylam), 4)
        self.tsunami_uyarisi = bool(tsunami_uyarisi)
        self.detay_url = detay_url
        self.tarih_utc = self._zaman_damgasini_cevir(zaman_ms)

    @staticmethod
    def _zaman_damgasini_cevir(zaman_ms: int) -> str:
        """Milisaniye cinsinden Unix zamanını okunabilir UTC metnine çevirir."""
        try:
            saniye = int(zaman_ms) / 1000
            tarih = datetime.fromtimestamp(saniye, tz=timezone.utc)
            return tarih.strftime("%Y-%m-%d %H:%M:%S UTC")
        except (TypeError, ValueError, OSError) as hata:
            raise VeriDogrulamaHatasi(f"Geçersiz zaman damgası: {zaman_ms}") from hata

    def risk_seviyesi(self) -> str:
        """Alt sınıflar tarafından özelleştirilen risk klasör/etiket adı."""
        return "Genel"

    def oneri_mesaji(self) -> str:
        """Alt sınıflar tarafından özelleştirilen durum değerlendirme mesajı."""
        return "Deprem verisi kaydedildi."

    def ozet_satiri(self) -> str:
        """Konsol ve metin raporları için tek satırlık özet üretir."""
        tsunami_notu = " [TSUNAMİ UYARISI]" if self.tsunami_uyarisi else ""
        return (
            f"M{self.buyukluk:.1f} | {self.risk_seviyesi():<11} | "
            f"{self.tarih_utc} | Derinlik: {self.derinlik_km:.1f} km | "
            f"{self.yer}{tsunami_notu}"
        )

    def sozluk_olarak(self) -> dict[str, object]:
        """CSV dosyasına yazmak için nesne alanlarını sözlüğe dönüştürür."""
        return {
            "tarih_utc": self.tarih_utc,
            "buyukluk": self.buyukluk,
            "risk_seviyesi": self.risk_seviyesi(),
            "yer": self.yer,
            "derinlik_km": self.derinlik_km,
            "enlem": self.enlem,
            "boylam": self.boylam,
            "tsunami_uyarisi": "Evet" if self.tsunami_uyarisi else "Hayır",
            "oneri": self.oneri_mesaji(),
            "detay_url": self.detay_url,
        }


class DusukRiskDeprem(DepremKaydi):
    """Büyüklüğü 4.5'in altında olan hafif depremler."""

    def risk_seviyesi(self) -> str:
        return "Dusuk_Risk"

    def oneri_mesaji(self) -> str:
        return "Rutin sismik izleme yeterlidir; acil müdahale gerekmez."


class OrtaRiskDeprem(DepremKaydi):
    """Büyüklüğü 4.5 ile 5.9 arasında olan orta şiddetli depremler."""

    def risk_seviyesi(self) -> str:
        return "Orta_Risk"

    def oneri_mesaji(self) -> str:
        return "Bölgedeki artçı sarsıntılar ve yapısal durumlar takip edilmelidir."


class YuksekRiskDeprem(DepremKaydi):
    """Büyüklüğü 6.0 ve üzerinde olan yüksek riskli depremler."""

    def risk_seviyesi(self) -> str:
        return "Yuksek_Risk"

    def oneri_mesaji(self) -> str:
        if self.tsunami_uyarisi:
            return "KRİTİK: Yüksek şiddet ve tsunami uyarısı mevcut! Acil durum izlenmeli."
        return "KRİTİK: Yüksek şiddetli deprem! Afet ve artçı bildirimleri izlenmeli."


def deprem_nesnesi_olustur(
    yer: str,
    buyukluk: float,
    zaman_ms: int,
    derinlik_km: float,
    enlem: float,
    boylam: float,
    tsunami_uyarisi: bool = False,
    detay_url: str = "",
) -> DepremKaydi:
    """Büyüklüğe göre uygun alt sınıftan (polimorfik) deprem nesnesi döndürür."""
    try:
        deger = float(buyukluk)
    except (TypeError, ValueError) as hata:
        raise VeriDogrulamaHatasi(f"Büyüklük sayısal olmalıdır: {buyukluk}") from hata

    parametreler = {
        "yer": yer,
        "buyukluk": deger,
        "zaman_ms": zaman_ms,
        "derinlik_km": derinlik_km,
        "enlem": enlem,
        "boylam": boylam,
        "tsunami_uyarisi": tsunami_uyarisi,
        "detay_url": detay_url,
    }

    if deger < 4.5:
        return DusukRiskDeprem(**parametreler)
    if deger < 6.0:
        return OrtaRiskDeprem(**parametreler)
    return YuksekRiskDeprem(**parametreler)
