"""Proje genelinde kullanılan özel hata (Exception) sınıfları."""


class DepremOtomasyonHatasi(Exception):
    """Uygulamaya özgü tüm hataların temel sınıfı."""

    def __init__(self, mesaj: str, hata_kodu: str = "OTO-001") -> None:
        super().__init__(mesaj)
        self.hata_kodu = hata_kodu


class ApiBaglantiHatasi(DepremOtomasyonHatasi):
    """API isteği, ağ bağlantısı veya JSON çözümleme hatalarında fırlatılır."""

    def __init__(self, mesaj: str, hata_kodu: str = "API-001") -> None:
        super().__init__(mesaj, hata_kodu=hata_kodu)


class VeriDogrulamaHatasi(DepremOtomasyonHatasi):
    """Geçersiz kullanıcı girdisi veya eksik/hatalı deprem verisinde fırlatılır."""

    def __init__(self, mesaj: str, hata_kodu: str = "VERI-001") -> None:
        super().__init__(mesaj, hata_kodu=hata_kodu)
