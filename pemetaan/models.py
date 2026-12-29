from django.db import models


# Master 6 kecamatan di Kota Mataram (tabel: sig_mataram.kecamatan)
class Kecamatan(models.Model):
    kecamatan_id = models.SmallIntegerField(primary_key=True)
    nama_kecamatan = models.CharField(max_length=50, unique=True)

    class Meta:
        managed = False
        db_table = 'kecamatan'
        ordering = ['kecamatan_id']
        verbose_name = 'Kecamatan'
        verbose_name_plural = 'Kecamatan'

    def __str__(self) -> str:
        return self.nama_kecamatan


# Data penduduk (2023), luas wilayah (2025), dan kepadatan resmi BPS (2023)
class Demografi(models.Model):
    demografi_id = models.AutoField(primary_key=True)
    kecamatan = models.ForeignKey(
        Kecamatan,
        on_delete=models.PROTECT,
        db_column='kecamatan_id',
        related_name='demografi_set',
    )
    jumlah_penduduk_laki_laki = models.IntegerField(null=True, blank=True)
    jumlah_penduduk_perempuan = models.IntegerField(null=True, blank=True)
    jumlah_penduduk_total = models.IntegerField(null=True, blank=True)
    luas_wilayah_km2 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    kepadatan_penduduk_jiwa_km2 = models.IntegerField(null=True, blank=True)
    tahun_penduduk = models.SmallIntegerField(null=True, blank=True)
    tahun_luas_wilayah = models.SmallIntegerField(null=True, blank=True)
    tahun_kepadatan = models.SmallIntegerField(null=True, blank=True)
    catatan = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'demografi'
        ordering = ['kecamatan_id']
        verbose_name = 'Demografi'
        verbose_name_plural = 'Demografi'

    def __str__(self) -> str:
        return f'Demografi {self.kecamatan.nama_kecamatan} ({self.tahun_penduduk})'


# Data fasilitas sekolah SD/MI, SMP/MTs, SMA/MA/SMK per kecamatan (2025/2026)
class Pendidikan(models.Model):
    pendidikan_id = models.AutoField(primary_key=True)
    kecamatan = models.OneToOneField(
        Kecamatan,
        on_delete=models.PROTECT,
        db_column='kecamatan_id',
        related_name='pendidikan',
    )
    jumlah_sd_mi = models.IntegerField(null=True, blank=True)
    jumlah_smp_mts = models.IntegerField(null=True, blank=True)
    jumlah_sma_ma_smk = models.IntegerField(null=True, blank=True)
    jumlah_sekolah_total = models.IntegerField(null=True, blank=True)
    persentase_tamat_sd = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    persentase_tamat_smp = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    persentase_tamat_sma_smk = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    persentase_tamat_d1_d3 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    persentase_tamat_s1 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    persentase_tamat_s2_s3 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    tahun_data_sekolah = models.CharField(max_length=20, null=True, blank=True)
    tahun_data_pendidikan = models.CharField(max_length=20, null=True, blank=True)
    catatan = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'pendidikan'
        ordering = ['kecamatan_id']
        verbose_name = 'Pendidikan'
        verbose_name_plural = 'Pendidikan'

    def __str__(self) -> str:
        return f'Pendidikan {self.kecamatan.nama_kecamatan}'


# Data ketenagakerjaan agregat tingkat Kota Mataram (2026, kecamatan_id = NULL)
class Ketenagakerjaan(models.Model):
    ketenagakerjaan_id = models.AutoField(primary_key=True)
    tingkat_wilayah = models.CharField(max_length=20)
    kecamatan = models.ForeignKey(
        Kecamatan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column='kecamatan_id',
        related_name='ketenagakerjaan_set',
    )
    nama_wilayah = models.CharField(max_length=60)
    jumlah_penduduk_bekerja = models.IntegerField(null=True, blank=True)
    jumlah_pengangguran = models.IntegerField(null=True, blank=True)
    jumlah_angkatan_kerja = models.IntegerField(null=True, blank=True)
    tahun_data = models.SmallIntegerField(null=True, blank=True)
    catatan = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'ketenagakerjaan'
        ordering = ['ketenagakerjaan_id']
        verbose_name = 'Ketenagakerjaan'
        verbose_name_plural = 'Ketenagakerjaan'

    def __str__(self) -> str:
        return f'Ketenagakerjaan {self.nama_wilayah} ({self.tahun_data})'


# Data kategori kesejahteraan (KK) dan penerima Bansos/BLTS per kecamatan (2024-2025)
class Kesejahteraan(models.Model):
    kesejahteraan_id = models.AutoField(primary_key=True)
    kecamatan = models.ForeignKey(
        Kecamatan,
        on_delete=models.PROTECT,
        db_column='kecamatan_id',
        related_name='kesejahteraan_set',
    )
    keluarga_pra_sejahtera_kk = models.IntegerField(null=True, blank=True)
    keluarga_sejahtera_golongan_i_ii_kk = models.IntegerField(null=True, blank=True)
    keluarga_sejahtera_golongan_iii_keatas_kk = models.IntegerField(null=True, blank=True)
    penerima_bansos_blts = models.IntegerField(null=True, blank=True)
    tahun_data = models.CharField(max_length=30, null=True, blank=True)
    catatan = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'kesejahteraan'
        ordering = ['kecamatan_id']
        verbose_name = 'Kesejahteraan'
        verbose_name_plural = 'Kesejahteraan'

    def __str__(self) -> str:
        return f'Kesejahteraan {self.kecamatan.nama_kecamatan} ({self.tahun_data})'


# Daftar referensi sumber data resmi BPS / instansi terkait
class SumberData(models.Model):
    sumber_id = models.AutoField(primary_key=True)
    kebutuhan_data = models.TextField()
    tahun_data = models.CharField(max_length=30, null=True, blank=True)
    instansi = models.CharField(max_length=200, null=True, blank=True)
    url = models.TextField(null=True, blank=True)
    catatan = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'sumber_data'
        ordering = ['sumber_id']
        verbose_name = 'Sumber Data'
        verbose_name_plural = 'Sumber Data'

    def __str__(self) -> str:
        return self.kebutuhan_data
