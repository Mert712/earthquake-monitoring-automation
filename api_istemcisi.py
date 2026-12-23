"""USGS Deprem API'si ile iletişim kuran istemci modülü."""

from datetime import datetime, timedelta, timezone
from json import JSONDecodeError, loads
from re import escape, search
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from hata_yonetimi import ApiBaglantiHatasi, VeriDogrulamaHatasi
from modeller import DepremKaydi, deprem_nesnesi_olustur


class UsgsDepremIstemcisi:
    """USGS GeoJSON API'sinden güncel deprem verilerini çeken sınıf."""

    TEMEL_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    TURKCE_DONUSUM = str.maketrans("çğıöşüÇĞİIÖŞÜ", "cgiosuCGIIOSU")

    # Türkçe/İngilizce ülke adlarını USGS arama kelimesine ve koordinat kutusuna eşler.
    BOLGE_AYARLARI: dict[str, tuple[str, tuple[float, float, float, float]]] = {
        "turkiye": ("turkey", (35.5, 42.5, 25.5, 45.0)),
        "turkey": ("turkey", (35.5, 42.5, 25.5, 45.0)),
        "tr": ("turkey", (35.5, 42.5, 25.5, 45.0)),
        "japonya": ("japan", (24.0, 46.0, 122.0, 149.0)),
        "japan": ("japan", (24.0, 46.0, 122.0, 149.0)),
        "endonezya": ("indonesia", (-11.5, 6.5, 94.5, 141.5)),
        "indonesia": ("indonesia", (-11.5, 6.5, 94.5, 141.5)),
        "yunanistan": ("greece", (34.5, 42.0, 19.0, 29.5)),
        "greece": ("greece", (34.5, 42.0, 19.0, 29.5)),
        "italya": ("italy", (36.0, 47.5, 6.5, 19.0)),
        "italy": ("italy", (36.0, 47.5, 6.5, 19.0)),
        "sili": ("chile", (-56.0, -17.0, -76.0, -66.0)),
        "chile": ("chile", (-56.0, -17.0, -76.0, -66.0)),
        "iran": ("iran", (25.0, 40.0, 44.0, 63.5)),
        "filipinler": ("philippines", (4.5, 21.5, 116.5, 127.0)),
        "philippines": ("philippines", (4.5, 21.5, 116.5, 127.0)),
        "meksika": ("mexico", (14.0, 33.0, -118.0, -86.0)),
        "mexico": ("mexico", (14.0, 33.0, -118.0, -86.0)),
        "yeni zelanda": ("new zealand", (-48.0, -34.0, 165.0, 179.0)),
        "new zealand": ("new zealand", (-48.0, -34.0, 165.0, 179.0)),
        "kaliforniya": ("california", (32.5, 42.0, -124.5, -114.0)),
        "california": ("california", (32.5, 42.0, -124.5, -114.0)),
        "alaska": ("alaska", (51.0, 71.5, -179.0, -130.0)),
        "cin": ("china", (18.0, 54.0, 73.0, 135.0)),
        "china": ("china", (18.0, 54.0, 73.0, 135.0)),
    }

    def __init__(self, zaman_asimi: int = 10) -> None:
        self.zaman_asimi = zaman_asimi
        self.son_atlanan_kayit_sayisi = 0

    @classmethod
    def _metni_normallestir(cls, metin: str) -> str:
        """Türkçe karakterleri sadeleştirip küçük harfe çevirir."""
        return metin.strip().translate(cls.TURKCE_DONUSUM).lower()

    def depremleri_getir(
        self,
        min_buyukluk: float = 4.0,
        adet: int = 20,
        bolge_filtresi: str = "",
    ) -> list[DepremKaydi]:
        """Belirtilen ölçütlere göre API'den depremleri alır ve nesne listesi döndürür."""
        if not (0.0 <= min_buyukluk <= 10.0):
            raise VeriDogrulamaHatasi(
                "Minimum büyüklük 0.0 ile 10.0 arasında olmalıdır.",
                hata_kodu="VERI-002",
            )
        if not (1 <= adet <= 200):
            raise VeriDogrulamaHatasi(
                "Kayıt adedi 1 ile 200 arasında olmalıdır.",
                hata_kodu="VERI-004",
            )

        norm_bolge = self._metni_normallestir(bolge_filtresi)
        if norm_bolge and any(karakter.isdigit() for karakter in norm_bolge):
            raise VeriDogrulamaHatasi(
                f"Bölge/ülke filtresi sayı içeremez: '{bolge_filtresi}'",
                hata_kodu="BOLGE-001",
            )
        bolge_ayari = self.BOLGE_AYARLARI.get(norm_bolge)
        aranacak_kelime = bolge_ayari[0] if bolge_ayari else norm_bolge

        # Bölge filtresi varsa API'den daha geniş zaman ve kayıt aralığı isteriz.
        api_limiti = min(200, max(adet * 5, 100)) if aranacak_kelime else adet
        sorgu_parametreleri: dict[str, object] = {
            "format": "geojson",
            "limit": api_limiti,
            "minmagnitude": min_buyukluk,
            "orderby": "time",
        }

        if bolge_ayari:
            min_enlem, max_enlem, min_boylam, max_boylam = bolge_ayari[1]
            baslangic_tarihi = (datetime.now(timezone.utc) - timedelta(days=180)).strftime("%Y-%m-%d")
            sorgu_parametreleri.update(
                {
                    "starttime": baslangic_tarihi,
                    "minlatitude": min_enlem,
                    "maxlatitude": max_enlem,
                    "minlongitude": min_boylam,
                    "maxlongitude": max_boylam,
                }
            )

        sorgu = urlencode(sorgu_parametreleri)
        tam_url = f"{self.TEMEL_URL}?{sorgu}"
        yanit_verisi = self._json_cek(tam_url)

        ham_kayitlar = yanit_verisi.get("features")
        if not isinstance(ham_kayitlar, list):
            raise ApiBaglantiHatasi("API yanıtında beklenen 'features' listesi bulunamadı.")

        depremler: list[DepremKaydi] = []
        self.son_atlanan_kayit_sayisi = 0

        for kayit in ham_kayitlar:
            try:
                deprem = self._ozellikten_nesne_uret(kayit)
            except VeriDogrulamaHatasi:
                # Tek bir bozuk kayıt tüm otomasyonu durdurmasın diye güvenle atlanır.
                self.son_atlanan_kayit_sayisi += 1
                continue

            if aranacak_kelime:
                norm_yer = self._metni_normallestir(deprem.yer)
                if not search(rf"\b{escape(aranacak_kelime)}\b", norm_yer):
                    continue

            depremler.append(deprem)
            if len(depremler) >= adet:
                break

        if aranacak_kelime and not depremler:
            raise VeriDogrulamaHatasi(
                f"'{bolge_filtresi}' adlı bölge bulunamadı veya bu bölgede eşleşen deprem kaydı yok.",
                hata_kodu="BOLGE-003",
            )

        return depremler

    def _json_cek(self, url: str) -> dict:
        """Verilen URL'den JSON verisini indirir ve ağ hatalarını yakalar."""
        istek = Request(url, headers={"User-Agent": "DepremTakipOtomasyonu/1.0"})

        try:
            with urlopen(istek, timeout=self.zaman_asimi) as yanit:
                icerik = yanit.read().decode("utf-8")
                veri = loads(icerik)
        except HTTPError as hata:
            raise ApiBaglantiHatasi(
                f"USGS API HTTP hatası ({hata.code}): {hata.reason}"
            ) from hata
        except URLError as hata:
            raise ApiBaglantiHatasi(
                f"USGS sunucusuna bağlanılamadı (internetinizi kontrol edin): {hata.reason}"
            ) from hata
        except TimeoutError as hata:
            raise ApiBaglantiHatasi("USGS API isteği zaman aşımına uğradı.") from hata
        except (UnicodeDecodeError, JSONDecodeError) as hata:
            raise ApiBaglantiHatasi("API yanıtı geçerli bir JSON olarak çözümlenemedi.") from hata

        if not isinstance(veri, dict):
            raise ApiBaglantiHatasi("API yanıtı beklenen sözlük (dict) formatında değil.")
        return veri

    @staticmethod
    def _ozellikten_nesne_uret(kayit: dict) -> DepremKaydi:
        """GeoJSON 'feature' sözlüğünü doğrulayıp DepremKaydi nesnesine çevirir."""
        try:
            ozellikler = kayit["properties"]
            koordinatlar = kayit["geometry"]["coordinates"]
            boylam, enlem, derinlik_km = koordinatlar[0], koordinatlar[1], koordinatlar[2]

            return deprem_nesnesi_olustur(
                yer=ozellikler.get("place") or "Bilinmeyen Konum",
                buyukluk=ozellikler["mag"],
                zaman_ms=ozellikler["time"],
                derinlik_km=derinlik_km,
                enlem=enlem,
                boylam=boylam,
                tsunami_uyarisi=bool(ozellikler.get("tsunami", 0)),
                detay_url=ozellikler.get("url") or "",
            )
        except (KeyError, TypeError, IndexError, ValueError) as hata:
            raise VeriDogrulamaHatasi("Deprem kaydı beklenen alanları içermiyor.") from hata
