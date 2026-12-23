"""Depremleri risk klasörlerine ayıran, CSV/TXT rapor üreten ve arşivleyen modül."""

from collections import Counter
from csv import DictWriter
from datetime import datetime
from pathlib import Path
from shutil import move

from hata_yonetimi import DepremOtomasyonHatasi
from modeller import DepremKaydi


class DepremRaporlayici:
    """Dosya düzenleme, arşivleme ve rapor üretimini otomatikleştiren sınıf."""

    CSV_ALANLARI = [
        "tarih_utc",
        "buyukluk",
        "risk_seviyesi",
        "yer",
        "derinlik_km",
        "enlem",
        "boylam",
        "tsunami_uyarisi",
        "oneri",
        "detay_url",
    ]

    def __init__(self, cikti_dizini: str | Path = "cikti_raporlari") -> None:
        self.cikti_dizini = Path(cikti_dizini)
        self.arsiv_dizini = self.cikti_dizini / "arsiv"

    def raporla(
        self,
        depremler: list[DepremKaydi],
        filtre_bilgisi: str = "Tüm Dünya",
    ) -> dict[str, object]:
        """Eski özetleri arşivler; yeni CSV ve özet TXT raporlarını oluşturur."""
        try:
            self.cikti_dizini.mkdir(parents=True, exist_ok=True)
            self.arsiv_dizini.mkdir(parents=True, exist_ok=True)

            arsivlenen_adet = self._eski_ozetleri_arsivle()
            zaman_etiketi = datetime.now().strftime("%Y%m%d_%H%M%S")

            gruplar: dict[str, list[DepremKaydi]] = {}
            for deprem in depremler:
                seviye = deprem.risk_seviyesi()
                gruplar.setdefault(seviye, []).append(deprem)

            csv_yollari: list[Path] = []
            for seviye, liste in gruplar.items():
                seviye_dizini = self.cikti_dizini / seviye
                seviye_dizini.mkdir(parents=True, exist_ok=True)
                csv_yolu = seviye_dizini / f"depremler_{zaman_etiketi}.csv"
                self._csv_yaz(csv_yolu, liste)
                csv_yollari.append(csv_yolu)

            ozet_yolu = self.cikti_dizini / f"ozet_rapor_{zaman_etiketi}.txt"
            self._ozet_rapor_yaz(ozet_yolu, depremler, filtre_bilgisi)

            return {
                "ozet_yolu": ozet_yolu,
                "csv_yollari": csv_yollari,
                "arsivlenen_adet": arsivlenen_adet,
            }
        except OSError as hata:
            raise DepremOtomasyonHatasi(
                f"Rapor dosyaları oluşturulurken dosya sistemi hatası oluştu: {hata}"
            ) from hata

    def _eski_ozetleri_arsivle(self) -> int:
        """Önceki çalıştırmalardan kalan özet raporları arşiv klasörüne taşır."""
        tasinan = 0
        for eski_dosya in self.cikti_dizini.glob("ozet_rapor_*.txt"):
            hedef = self.arsiv_dizini / eski_dosya.name
            if hedef.exists():
                hedef = self.arsiv_dizini / f"{eski_dosya.stem}_yedek{eski_dosya.suffix}"
            move(str(eski_dosya), str(hedef))
            tasinan += 1
        return tasinan

    def _csv_yaz(self, dosya_yolu: Path, depremler: list[DepremKaydi]) -> None:
        """Verilen deprem listesini Excel uyumlu UTF-8 BOM CSV olarak kaydeder."""
        with dosya_yolu.open("w", newline="", encoding="utf-8-sig") as dosya:
            yazici = DictWriter(dosya, fieldnames=self.CSV_ALANLARI, delimiter=";")
            yazici.writeheader()
            for deprem in depremler:
                yazici.writerow(deprem.sozluk_olarak())

    def _ozet_rapor_yaz(
        self,
        dosya_yolu: Path,
        depremler: list[DepremKaydi],
        filtre_bilgisi: str,
    ) -> None:
        """İstatistiksel özet ve risk değerlendirme raporunu metin dosyasına yazar."""
        olusturma_zamani = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        satirlar = [
            "=" * 70,
            "KÜRESEL DEPREM İZLEME VE RİSK SINIFLANDIRMA RAPORU",
            "=" * 70,
            f"Rapor Tarihi   : {olusturma_zamani}",
            f"Bölge Filtresi : {filtre_bilgisi}",
            f"Toplam Kayıt   : {len(depremler)}",
        ]

        if not depremler:
            satirlar.extend(
                [
                    "",
                    "Belirtilen ölçütlere uygun deprem kaydı bulunamadı.",
                    "=" * 70,
                ]
            )
            dosya_yolu.write_text("\n".join(satirlar), encoding="utf-8")
            return

        buyuklukler = [d.buyukluk for d in depremler]
        dagilim = Counter(d.risk_seviyesi() for d in depremler)
        tsunami_sayisi = sum(1 for d in depremler if d.tsunami_uyarisi)
        sirali_depremler = sorted(depremler, key=lambda d: d.buyukluk, reverse=True)
        en_siddetli = sirali_depremler[0]

        satirlar.extend(
            [
                f"Ortalama Büyüklük : {sum(buyuklukler) / len(buyuklukler):.2f}",
                f"En Büyük Deprem   : M{en_siddetli.buyukluk:.1f} - {en_siddetli.yer}",
                f"En Küçük Deprem   : M{min(buyuklukler):.1f}",
                f"Tsunami Uyarısı   : {tsunami_sayisi} kayıt",
                "",
                "--- Risk Dağılımı ---",
                f"  * Düşük Risk  (< 4.5)     : {dagilim.get('Dusuk_Risk', 0)}",
                f"  * Orta Risk   (4.5 - 5.9): {dagilim.get('Orta_Risk', 0)}",
                f"  * Yüksek Risk (>= 6.0)   : {dagilim.get('Yuksek_Risk', 0)}",
                "",
                "--- En Şiddetli İlk 5 Deprem ve Değerlendirme ---",
            ]
        )

        for sira, deprem in enumerate(sirali_depremler[:5], start=1):
            satirlar.append(f"{sira}. {deprem.ozet_satiri()}")
            satirlar.append(f"   Öneri: {deprem.oneri_mesaji()}")

        satirlar.append("=" * 70)
        dosya_yolu.write_text("\n".join(satirlar), encoding="utf-8")
