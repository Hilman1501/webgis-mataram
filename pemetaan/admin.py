from django.contrib import admin

from .models import Demografi, Kecamatan, Kesejahteraan, Ketenagakerjaan, Pendidikan, SumberData


@admin.register(Kecamatan)
class KecamatanAdmin(admin.ModelAdmin):
    list_display = ('kecamatan_id', 'nama_kecamatan')
    ordering = ('kecamatan_id',)


@admin.register(Demografi)
class DemografiAdmin(admin.ModelAdmin):
    list_display = (
        'kecamatan',
        'jumlah_penduduk_laki_laki',
        'jumlah_penduduk_perempuan',
        'jumlah_penduduk_total',
        'luas_wilayah_km2',
        'kepadatan_penduduk_jiwa_km2',
        'tahun_penduduk',
    )


@admin.register(Pendidikan)
class PendidikanAdmin(admin.ModelAdmin):
    list_display = (
        'kecamatan',
        'jumlah_sd_mi',
        'jumlah_smp_mts',
        'jumlah_sma_ma_smk',
        'jumlah_sekolah_total',
        'tahun_data_sekolah',
    )


@admin.register(Ketenagakerjaan)
class KetenagakerjaanAdmin(admin.ModelAdmin):
    list_display = (
        'tingkat_wilayah',
        'nama_wilayah',
        'jumlah_penduduk_bekerja',
        'jumlah_pengangguran',
        'jumlah_angkatan_kerja',
        'tahun_data',
    )


@admin.register(Kesejahteraan)
class KesejahteraanAdmin(admin.ModelAdmin):
    list_display = (
        'kecamatan',
        'keluarga_pra_sejahtera_kk',
        'keluarga_sejahtera_golongan_i_ii_kk',
        'keluarga_sejahtera_golongan_iii_keatas_kk',
        'penerima_bansos_blts',
        'tahun_data',
    )


@admin.register(SumberData)
class SumberDataAdmin(admin.ModelAdmin):
    list_display = ('sumber_id', 'kebutuhan_data', 'tahun_data', 'instansi')
