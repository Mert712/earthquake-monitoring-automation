"""Projedeki OOP modelleri, hata yönetimi ve dosya otomasyonu için birim testler."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from urllib.error import URLError

from api_istemcisi import UsgsDepremIstemcisi
from hata_yonetimi import ApiBaglantiHatasi, VeriDogrulamaHatasi
from main import _bolge_dogrula, gecerli_girdi_al
from modeller import (
    DusukRiskDeprem,
    OrtaRiskDeprem,
    YuksekRiskDeprem,
    deprem_nesnesi_olustur,
)
from raporlayici import DepremRaporlayici


class DepremOtomasyonTestleri(TestCase):
    """Sınıflandırma, try-except hata yakalama ve rapor arşivleme testleri."""

    def test_oop_risk_siniflandirma_ve_polimorfizm(self) -> None:
        dusuk = deprem_nesnesi_olustur("Ege Denizi", 4.1, 1794757274978, 10.0, 38.5, 26.8)
        orta = deprem_nesnesi_olustur("Marmara", 5.2, 1794757274978, 12.0, 40.8, 28.9)
        yuksek = deprem_nesnesi_olustur("Pasifik", 6.7, 1794757274978, 25.0, 1.7, 122.1, True)

        self.assertIsInstance(dusuk, DusukRiskDeprem)
        self.assertIsInstance(orta, OrtaRiskDeprem)
        self.assertIsInstance(yuksek, YuksekRiskDeprem)

        self.assertEqual(dusuk.risk_seviyesi(), "Dusuk_Risk")
        self.assertEqual(orta.risk_seviyesi(), "Orta_Risk")
        self.assertEqual(yuksek.risk_seviyesi(), "Yuksek_Risk")
        self.assertIn("tsunami", yuksek.oneri_mesaji().lower())

    def test_gecersiz_buyuklukte_hata_firlatir(self) -> None:
        with self.assertRaises(VeriDogrulamaHatasi):
            deprem_nesnesi_olustur("Test Yeri", 12.5, 1794757274978, 5.0, 39.0, 35.0)

        with self.assertRaises(VeriDogrulamaHatasi):
            deprem_nesnesi_olustur("Test Yeri", "metin", 1794757274978, 5.0, 39.0, 35.0)

    def test_api_baglanti_hatasini_yakalar(self) -> None:
        istemci = UsgsDepremIstemcisi(zaman_asimi=2)
        with patch("api_istemcisi.urlopen", side_effect=URLError("Ağ erişimi yok")):
            with self.assertRaises(ApiBaglantiHatasi):
                istemci.depremleri_getir(min_buyukluk=4.0, adet=5)

    def test_eksik_api_kaydini_atlayip_gecerlileri_alir(self) -> None:
        sahte_yanit = {
            "features": [
                {
                    "properties": {"place": "Bozuk Kayıt", "mag": None, "time": 1794757274978},
                    "geometry": {"coordinates": [30.0, 40.0, 10.0]},
                },
                {
                    "properties": {"place": "10 km N of Izmir", "mag": 4.8, "time": 1794757274978, "tsunami": 0},
                    "geometry": {"coordinates": [27.1, 38.4, 8.5]},
                },
            ]
        }
        istemci = UsgsDepremIstemcisi()
        with patch.object(istemci, "_json_cek", return_value=sahte_yanit):
            sonuc = istemci.depremleri_getir(min_buyukluk=4.0, adet=5)

        self.assertEqual(len(sonuc), 1)
        self.assertEqual(istemci.son_atlanan_kayit_sayisi, 1)
        self.assertIsInstance(sonuc[0], OrtaRiskDeprem)

    def test_rapor_olusturma_ve_eski_rapor_arsivleme(self) -> None:
        with TemporaryDirectory() as gecici_dizin:
            cikti_yolu = Path(gecici_dizin) / "cikti_raporlari"
            cikti_yolu.mkdir(parents=True)
            eski_rapor = cikti_yolu / "ozet_rapor_20250101_120000.txt"
            eski_rapor.write_text("eski içerik", encoding="utf-8")

            depremler = [
                deprem_nesnesi_olustur("Test Bölgesi", 4.2, 1794757274978, 10.0, 38.0, 27.0),
                deprem_nesnesi_olustur("Test Okyanus", 6.4, 1794757274978, 30.0, 1.0, 120.0, True),
            ]
            raporlayici = DepremRaporlayici(cikti_dizini=cikti_yolu)
            sonuc = raporlayici.raporla(depremler, filtre_bilgisi="Test")

            self.assertEqual(sonuc["arsivlenen_adet"], 1)
            self.assertFalse(eski_rapor.exists())
            self.assertTrue((cikti_yolu / "arsiv" / eski_rapor.name).exists())
            self.assertTrue(sonuc["ozet_yolu"].exists())
            self.assertTrue((cikti_yolu / "Dusuk_Risk").is_dir())
            self.assertTrue((cikti_yolu / "Yuksek_Risk").is_dir())


    def test_turkiye_filtresi_koordinat_ve_ingilizce_esleme_kullanir(self) -> None:
        sahte_yanit = {
            "features": [
                {
                    "properties": {"place": "17 km NW of Imamoglu, Turkey", "mag": 4.7, "time": 1794757274978},
                    "geometry": {"coordinates": [35.5, 37.3, 10.0]},
                },
                {
                    "properties": {"place": "23 km SW of Amorgos, Greece", "mag": 4.1, "time": 1794757274978},
                    "geometry": {"coordinates": [25.7, 36.7, 10.0]},
                },
            ]
        }
        istemci = UsgsDepremIstemcisi()
        with patch.object(istemci, "_json_cek", return_value=sahte_yanit) as sahte_cek:
            sonuc = istemci.depremleri_getir(min_buyukluk=4.0, adet=10, bolge_filtresi="TÜRKİYE")

        cagrilan_url = sahte_cek.call_args[0][0]
        self.assertIn("minlatitude=35.5", cagrilan_url)
        self.assertIn("maxlongitude=45.0", cagrilan_url)
        self.assertEqual(len(sonuc), 1)
        self.assertIn("Turkey", sonuc[0].yer)

    def test_bolgeye_sayi_girilince_hata_kodu_verir_ve_tekrar_sorar(self) -> None:
        with self.assertRaises(VeriDogrulamaHatasi) as hata_bilgisi:
            _bolge_dogrula("123")
        self.assertEqual(hata_bilgisi.exception.hata_kodu, "BOLGE-001")

        with self.assertRaises(VeriDogrulamaHatasi) as sembol_hatasi:
            _bolge_dogrula("???")
        self.assertEqual(sembol_hatasi.exception.hata_kodu, "BOLGE-002")

        with patch("builtins.input", side_effect=["123", "???", "Türkiye"]):
            secilen = gecerli_girdi_al("Bölge: ", _bolge_dogrula)
        self.assertEqual(secilen, "Türkiye")

        istemci = UsgsDepremIstemcisi()
        with self.assertRaises(VeriDogrulamaHatasi):
            istemci.depremleri_getir(min_buyukluk=4.0, adet=5, bolge_filtresi="42")

    def test_olmayan_bolgede_hata_kodu_firlatir(self) -> None:
        sahte_yanit = {
            "features": [
                {
                    "properties": {"place": "21 km E of Anchor Point, Alaska", "mag": 4.5, "time": 1794757274978},
                    "geometry": {"coordinates": [-151.5, 59.7, 40.0]},
                }
            ]
        }
        istemci = UsgsDepremIstemcisi()
        with patch.object(istemci, "_json_cek", return_value=sahte_yanit):
            with self.assertRaises(VeriDogrulamaHatasi) as hata_bilgisi:
                istemci.depremleri_getir(min_buyukluk=4.0, adet=5, bolge_filtresi="as")
        self.assertEqual(hata_bilgisi.exception.hata_kodu, "BOLGE-003")

    def test_uluslararasi_karakterli_yer_adi_raporlanir(self) -> None:
        kayit = deprem_nesnesi_olustur(
            "12 km ENE of Pāhala, Hawaii",
            4.3,
            1794757274978,
            31.2,
            19.24,
            -155.37,
        )
        with TemporaryDirectory() as gecici_dizin:
            raporlayici = DepremRaporlayici(cikti_dizini=Path(gecici_dizin))
            sonuc = raporlayici.raporla([kayit], filtre_bilgisi="Hawaii")
            icerik = sonuc["ozet_yolu"].read_text(encoding="utf-8")
            self.assertIn("Pāhala", icerik)


if __name__ == "__main__":
    main()
