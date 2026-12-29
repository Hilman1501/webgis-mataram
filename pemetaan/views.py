import csv
import json
from pathlib import Path

from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Max
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from .models import Demografi, Kecamatan, Kesejahteraan, Ketenagakerjaan, Pendidikan, SumberData

# Lokasi file GeoJSON batas poligon 6 kecamatan Kota Mataram
GEOJSON_PATH = Path(__file__).resolve().parent / 'data' / 'mataram_kecamatan.geojson'

# Konfigurasi 7 indikator peta tematik (label, satuan, tahun data, dan palet warna choropleth)
THEMATIC_METRICS = {
    'kepadatan_penduduk': {
        'label': 'Kepadatan Penduduk',
        'unit': 'jiwa/km²',
        'category': 'Demografi',
        'year': '2023 (Resmi BPS)',
        'palette': ['#dcfce7', '#86efac', '#22c55e', '#15803d', '#14532d'],
    },
    'jumlah_penduduk': {
        'label': 'Jumlah Penduduk',
        'unit': 'jiwa',
        'category': 'Demografi',
        'year': '2023',
        'palette': ['#e0f2fe', '#7dd3fc', '#0284c7', '#0369a1', '#0c4a6e'],
    },
    'luas_wilayah': {
        'label': 'Luas Wilayah',
        'unit': 'km²',
        'category': 'Demografi',
        'year': '2025',
        'palette': ['#ecfeff', '#67e8f9', '#06b6d4', '#0e7490', '#164e63'],
    },
    'jumlah_sekolah': {
        'label': 'Total Sekolah (SD/SMP/SMA)',
        'unit': 'sekolah',
        'category': 'Pendidikan',
        'year': '2025/2026',
        'palette': ['#ede9fe', '#c4b5fd', '#8b5cf6', '#6d28d9', '#4c1d95'],
    },
    'pra_sejahtera': {
        'label': 'Keluarga Pra Sejahtera',
        'unit': 'KK',
        'category': 'Kesejahteraan',
        'year': '2024 - 2025',
        'palette': ['#fee2e2', '#fca5a5', '#ef4444', '#b91c1c', '#7f1d1d'],
    },
    'sejahtera_iii_keatas': {
        'label': 'Keluarga Sejahtera G III+',
        'unit': 'KK',
        'category': 'Kesejahteraan',
        'year': '2024 - 2025',
        'palette': ['#d1fae5', '#6ee7b7', '#10b981', '#047857', '#064e3b'],
    },
    'penerima_bansos': {
        'label': 'Penerima Bansos / BLTS',
        'unit': 'penerima',
        'category': 'Kesejahteraan',
        'year': '2024 - 2025',
        'palette': ['#fef3c7', '#fcd34d', '#f59e0b', '#b45309', '#78350f'],
    },
}


# Membaca file GeoJSON poligon kecamatan dari folder pemetaan/data/
def _load_base_geojson() -> dict:
    return json.loads(GEOJSON_PATH.read_text(encoding='utf-8'))


# Menggabungkan (join) data PostgreSQL: kecamatan + demografi + pendidikan + kesejahteraan
def _build_kecamatan_records(params=None) -> list[dict]:
    kecamatan_qs = Kecamatan.objects.all().order_by('kecamatan_id')
    demografi_map = {d.kecamatan_id: d for d in Demografi.objects.all()}
    pendidikan_map = {p.kecamatan_id: p for p in Pendidikan.objects.all()}
    kesejahteraan_map = {w.kecamatan_id: w for w in Kesejahteraan.objects.all()}

    records = []
    for k in kecamatan_qs:
        d = demografi_map.get(k.kecamatan_id)
        p = pendidikan_map.get(k.kecamatan_id)
        w = kesejahteraan_map.get(k.kecamatan_id)

        laki = d.jumlah_penduduk_laki_laki if d else None
        perempuan = d.jumlah_penduduk_perempuan if d else None
        total_penduduk = d.jumlah_penduduk_total if d else None
        luas = float(d.luas_wilayah_km2) if (d and d.luas_wilayah_km2 is not None) else None
        kepadatan = d.kepadatan_penduduk_jiwa_km2 if d else None

        pra = w.keluarga_pra_sejahtera_kk if w else None
        s_1_2 = w.keluarga_sejahtera_golongan_i_ii_kk if w else None
        s_3_plus = w.keluarga_sejahtera_golongan_iii_keatas_kk if w else None

        records.append(
            {
                'kecamatan_id': k.kecamatan_id,
                'nama_kecamatan': k.nama_kecamatan,
                # Demografi
                'jumlah_penduduk_laki_laki': laki,
                'jumlah_penduduk_perempuan': perempuan,
                'jumlah_penduduk': total_penduduk,
                'luas_wilayah': luas,
                'kepadatan_penduduk': kepadatan,
                'tahun_penduduk': d.tahun_penduduk if d else None,
                'tahun_luas_wilayah': d.tahun_luas_wilayah if d else None,
                'tahun_kepadatan': d.tahun_kepadatan if d else None,
                'catatan_demografi': d.catatan if d else None,
                # Pendidikan
                'jumlah_sd_mi': p.jumlah_sd_mi if p else None,
                'jumlah_smp_mts': p.jumlah_smp_mts if p else None,
                'jumlah_sma_ma_smk': p.jumlah_sma_ma_smk if p else None,
                'jumlah_sekolah': p.jumlah_sekolah_total if p else None,
                'tahun_data_sekolah': p.tahun_data_sekolah if p else None,
                'catatan_pendidikan': p.catatan if p else None,
                # Kesejahteraan
                'pra_sejahtera': pra,
                'sejahtera_i_ii': s_1_2,
                'sejahtera_iii_keatas': s_3_plus,
                'penerima_bansos': w.penerima_bansos_blts if w else None,
                'tahun_kesejahteraan': w.tahun_data if w else None,
                'catatan_kesejahteraan': w.catatan if w else None,
            }
        )

    if params:
        kec_filter = params.get('kecamatan', '').strip()
        if kec_filter:
            if kec_filter.isdigit():
                records = [r for r in records if r['kecamatan_id'] == int(kec_filter)]
            else:
                records = [r for r in records if r['nama_kecamatan'].lower() == kec_filter.lower()]

        q = params.get('q', '').strip().lower()
        if q:
            records = [r for r in records if q in r['nama_kecamatan'].lower()]

    return records


# Halaman utama WebGIS Dashboard (/) dan (/dashboard/)
@ensure_csrf_cookie
def index(request):
    return render(request, 'pemetaan/index.html')


# API Peta Tematik: menggabungkan poligon GeoJSON dengan atribut database sesuai indikator (?tema=)
def api_mataram_geojson(request):
    try:
        all_records = _build_kecamatan_records()
        filtered_records = _build_kecamatan_records(request.GET)
        filtered_ids = {r['kecamatan_id'] for r in filtered_records}
        rec_map = {r['kecamatan_id']: r for r in all_records}

        metric_key = request.GET.get('tema', 'kepadatan_penduduk').strip()
        if metric_key not in THEMATIC_METRICS:
            metric_key = 'kepadatan_penduduk'
        metric_meta = THEMATIC_METRICS[metric_key]

        base_geo = _load_base_geojson()
        values = [r[metric_key] for r in all_records if r.get(metric_key) is not None]
        min_val = min(values) if values else 0
        max_val = max(values) if values else 0

        features = []
        for feat in base_geo.get('features', []):
            kid = feat['properties']['kecamatan_id']
            rec = rec_map.get(kid, {})
            props = {
                **feat['properties'],
                **rec,
                'is_selected': kid in filtered_ids,
                'active_metric': metric_key,
                'active_value': rec.get(metric_key),
            }
            features.append(
                {
                    'type': 'Feature',
                    'geometry': feat['geometry'],
                    'properties': props,
                }
            )

        return JsonResponse(
            {
                'type': 'FeatureCollection',
                'features': features,
                'meta': {
                    'tema': metric_key,
                    'metric': metric_meta,
                    'min_value': min_val,
                    'max_value': max_val,
                    'total_kecamatan': len(all_records),
                    'selected_count': len(filtered_ids),
                },
            }
        )
    except DatabaseError as exc:
        return JsonResponse(
            {
                'error': 'Gagal terhubung ke database PostgreSQL sig_mataram.',
                'detail': str(exc),
            },
            status=503,
        )


# API Statistik: mengirim angka KPI, grafik perbandingan/donut, ketenagakerjaan kota, dan sumber data
def api_mataram_statistik(request):
    try:
        all_records = _build_kecamatan_records()
        records = _build_kecamatan_records(request.GET)

        total_penduduk = sum(r['jumlah_penduduk'] or 0 for r in records)
        total_laki = sum(r['jumlah_penduduk_laki_laki'] or 0 for r in records)
        total_perempuan = sum(r['jumlah_penduduk_perempuan'] or 0 for r in records)
        total_luas = round(sum(r['luas_wilayah'] or 0 for r in records), 2)
        rata_kepadatan = (
            round(sum(r['kepadatan_penduduk'] or 0 for r in records) / len(records))
            if records
            else 0
        )
        total_sekolah = sum(r['jumlah_sekolah'] or 0 for r in records)
        total_sd = sum(r['jumlah_sd_mi'] or 0 for r in records)
        total_smp = sum(r['jumlah_smp_mts'] or 0 for r in records)
        total_sma = sum(r['jumlah_sma_ma_smk'] or 0 for r in records)

        total_pra = sum(r['pra_sejahtera'] or 0 for r in records)
        total_s_1_2 = sum(r['sejahtera_i_ii'] or 0 for r in records)
        total_s_3_plus = sum(r['sejahtera_iii_keatas'] or 0 for r in records)
        total_bansos = sum(r['penerima_bansos'] or 0 for r in records)
        total_kk = total_pra + total_s_1_2 + total_s_3_plus

        def pct(val, denom):
            return round((val / denom) * 100, 1) if denom else 0.0

        # Ketenagakerjaan (agregat tingkat Kota Mataram)
        tk_rows = list(
            Ketenagakerjaan.objects.values(
                'tingkat_wilayah',
                'nama_wilayah',
                'jumlah_penduduk_bekerja',
                'jumlah_pengangguran',
                'jumlah_angkatan_kerja',
                'tahun_data',
                'catatan',
            )
        )
        ketenagakerjaan_kota = tk_rows[0] if tk_rows else None

        # Sumber Data resmi
        sumber_list = list(
            SumberData.objects.values(
                'sumber_id', 'kebutuhan_data', 'tahun_data', 'instansi', 'url', 'catatan'
            )
        )

        # Diagram Bulat (gaya gis_umkm_coffeeshop)
        diagram_gender = [
            {'label': 'Laki-laki', 'full_label': 'Penduduk Laki-laki (2023)', 'count': total_laki, 'percentage': pct(total_laki, total_penduduk)},
            {'label': 'Perempuan', 'full_label': 'Penduduk Perempuan (2023)', 'count': total_perempuan, 'percentage': pct(total_perempuan, total_penduduk)},
        ]

        diagram_sekolah = [
            {'label': 'SD / MI', 'full_label': 'Sekolah Dasar / MI (2025/2026)', 'count': total_sd, 'percentage': pct(total_sd, total_sekolah)},
            {'label': 'SMP / MTs', 'full_label': 'SMP / MTs (2025/2026)', 'count': total_smp, 'percentage': pct(total_smp, total_sekolah)},
            {'label': 'SMA / MA / SMK', 'full_label': 'SMA / MA / SMK (2025/2026)', 'count': total_sma, 'percentage': pct(total_sma, total_sekolah)},
        ]

        diagram_kesejahteraan = [
            {'label': 'Pra Sejahtera', 'full_label': 'Keluarga Pra Sejahtera (KK)', 'count': total_pra, 'percentage': pct(total_pra, total_kk)},
            {'label': 'Sejahtera G I & II', 'full_label': 'Keluarga Sejahtera Gol. I & II (KK)', 'count': total_s_1_2, 'percentage': pct(total_s_1_2, total_kk)},
            {'label': 'Sejahtera G III+', 'full_label': 'Keluarga Sejahtera Gol. III Keatas (KK)', 'count': total_s_3_plus, 'percentage': pct(total_s_3_plus, total_kk)},
        ]

        diagram_penduduk_kec = [
            {
                'label': r['nama_kecamatan'],
                'full_label': f"Kecamatan {r['nama_kecamatan']}",
                'count': r['jumlah_penduduk'] or 0,
                'percentage': pct(r['jumlah_penduduk'] or 0, total_penduduk),
            }
            for r in sorted(records, key=lambda x: x['jumlah_penduduk'] or 0, reverse=True)
        ]

        diagram_bansos_kec = [
            {
                'label': r['nama_kecamatan'],
                'full_label': f"Kecamatan {r['nama_kecamatan']}",
                'count': r['penerima_bansos'] or 0,
                'percentage': pct(r['penerima_bansos'] or 0, total_bansos),
            }
            for r in sorted(records, key=lambda x: x['penerima_bansos'] or 0, reverse=True)
        ]

        diagram_ketenagakerjaan = []
        if ketenagakerjaan_kota:
            ak = ketenagakerjaan_kota['jumlah_angkatan_kerja'] or 0
            bekerja = ketenagakerjaan_kota['jumlah_penduduk_bekerja'] or 0
            pengangguran = ketenagakerjaan_kota['jumlah_pengangguran'] or 0
            diagram_ketenagakerjaan = [
                {'label': 'Penduduk Bekerja', 'full_label': 'Penduduk Bekerja (Kota Mataram 2026)', 'count': bekerja, 'percentage': pct(bekerja, ak)},
                {'label': 'Pengangguran', 'full_label': 'Pengangguran Terbuka (Kota Mataram 2026)', 'count': pengangguran, 'percentage': pct(pengangguran, ak)},
            ]

        return JsonResponse(
            {
                'ringkasan': {
                    'total_kecamatan': len(records),
                    'total_penduduk': total_penduduk,
                    'total_laki_laki': total_laki,
                    'total_perempuan': total_perempuan,
                    'total_luas_km2': total_luas,
                    'rata_kepadatan': rata_kepadatan,
                    'total_sekolah': total_sekolah,
                    'total_sd_mi': total_sd,
                    'total_smp_mts': total_smp,
                    'total_sma_ma_smk': total_sma,
                    'total_pra_sejahtera': total_pra,
                    'total_sejahtera_i_ii': total_s_1_2,
                    'total_sejahtera_iii_keatas': total_s_3_plus,
                    'total_kk_terdata': total_kk,
                    'total_penerima_bansos': total_bansos,
                },
                'kecamatan_list': records,
                'ketenagakerjaan_kota': ketenagakerjaan_kota,
                'sumber_data': sumber_list,
                'diagrams': {
                    'diagram_penduduk_kec': diagram_penduduk_kec,
                    'diagram_gender': diagram_gender,
                    'diagram_sekolah': diagram_sekolah,
                    'diagram_kesejahteraan': diagram_kesejahteraan,
                    'diagram_bansos_kec': diagram_bansos_kec,
                    'diagram_ketenagakerjaan': diagram_ketenagakerjaan,
                },
                'filters': {
                    'kecamatan': [
                        {'kecamatan_id': r['kecamatan_id'], 'nama_kecamatan': r['nama_kecamatan']}
                        for r in all_records
                    ],
                    'tema': [
                        {'key': k, 'label': v['label'], 'unit': v['unit'], 'category': v['category'], 'year': v['year']}
                        for k, v in THEMATIC_METRICS.items()
                    ],
                },
            }
        )
    except DatabaseError as exc:
        return JsonResponse(
            {
                'error': 'Gagal memuat statistik dari database PostgreSQL sig_mataram.',
                'detail': str(exc),
            },
            status=503,
        )


# API Tabel Kecamatan: daftar lengkap atribut 6 kecamatan dengan pencarian (?q=) dan pengurutan (?sort=)
def api_mataram_kecamatan(request):
    try:
        records = _build_kecamatan_records(request.GET)
        sort_by = request.GET.get('sort', 'id').strip()
        sort_key_map = {
            'id': (lambda r: r['kecamatan_id'], False),
            'nama': (lambda r: r['nama_kecamatan'], False),
            'penduduk': (lambda r: r['jumlah_penduduk'] or 0, True),
            'kepadatan': (lambda r: r['kepadatan_penduduk'] or 0, True),
            'luas': (lambda r: r['luas_wilayah'] or 0, True),
            'sekolah': (lambda r: r['jumlah_sekolah'] or 0, True),
            'pra_sejahtera': (lambda r: r['pra_sejahtera'] or 0, True),
            'bansos': (lambda r: r['penerima_bansos'] or 0, True),
        }
        key_fn, reverse = sort_key_map.get(sort_by, (lambda r: r['kecamatan_id'], False))
        records = sorted(records, key=key_fn, reverse=reverse)
        return JsonResponse({'total': len(records), 'items': records})
    except DatabaseError as exc:
        return JsonResponse(
            {'error': 'Gagal memuat daftar kecamatan.', 'detail': str(exc)},
            status=503,
        )


# API Ekspor CSV: mengunduh seluruh data kecamatan dalam format CSV ramah Excel
def api_mataram_export_csv(request):
    records = _build_kecamatan_records(request.GET)

    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="sig_demografi_sosek_kota_mataram.csv"'

    writer = csv.writer(response)
    writer.writerow(
        [
            'ID Kecamatan',
            'Kecamatan',
            'Penduduk Laki-laki (2023)',
            'Penduduk Perempuan (2023)',
            'Jumlah Penduduk (2023)',
            'Luas Wilayah km2 (2025)',
            'Kepadatan Penduduk jiwa/km2 (2023)',
            'Jumlah SD/MI (2025/2026)',
            'Jumlah SMP/MTs (2025/2026)',
            'Jumlah SMA/MA/SMK (2025/2026)',
            'Total Sekolah (2025/2026)',
            'Keluarga Pra Sejahtera KK (2024-2025)',
            'Keluarga Sejahtera G I & II KK (2024-2025)',
            'Keluarga Sejahtera G III+ KK (2024-2025)',
            'Penerima Bansos / BLTS (2024-2025)',
        ]
    )
    for r in records:
        writer.writerow(
            [
                r['kecamatan_id'],
                r['nama_kecamatan'],
                r['jumlah_penduduk_laki_laki'],
                r['jumlah_penduduk_perempuan'],
                r['jumlah_penduduk'],
                r['luas_wilayah'],
                r['kepadatan_penduduk'],
                r['jumlah_sd_mi'],
                r['jumlah_smp_mts'],
                r['jumlah_sma_ma_smk'],
                r['jumlah_sekolah'],
                r['pra_sejahtera'],
                r['sejahtera_i_ii'],
                r['sejahtera_iii_keatas'],
                r['penerima_bansos'],
            ]
        )
    return response


# API Unduh Excel: mengunduh file Data_SIG_Kota_Mataram_Final.xlsx lengkap 7 sheet
def api_mataram_export_excel(request):
    excel_path = Path(__file__).resolve().parent.parent / 'database' / 'Data_SIG_Kota_Mataram_Final.xlsx'
    if not excel_path.exists():
        return JsonResponse({'error': 'File Excel tidak ditemukan.'}, status=404)
    return FileResponse(
        excel_path.open('rb'),
        as_attachment=True,
        filename='Data_SIG_Kota_Mataram_Final.xlsx',
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


def _to_int(val):
    if val in (None, ''):
        return None
    return int(val)


def _to_float(val):
    if val in (None, ''):
        return None
    return float(val)


def _save_base_geojson(data: dict) -> None:
    GEOJSON_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def _sync_geojson_feature(kecamatan_id: int, nama_kecamatan: str, polygon_text: str | None = None) -> None:
    """Sinkronkan nama kecamatan (dan poligon opsional) pada file mataram_kecamatan.geojson."""
    geo = _load_base_geojson()
    features = geo.get('features', [])
    existing = next((f for f in features if f.get('properties', {}).get('kecamatan_id') == kecamatan_id), None)

    coords = None
    if polygon_text and polygon_text.strip():
        parsed = json.loads(polygon_text)
        if not isinstance(parsed, list) or len(parsed) < 4:
            raise ValueError('Koordinat poligon harus berupa array JSON minimal 4 titik [[lng, lat], ...].')
        if parsed[0] != parsed[-1]:
            parsed.append(parsed[0])
        coords = [parsed]

    if existing:
        existing['properties']['nama_kecamatan'] = nama_kecamatan
        if coords is not None:
            existing['geometry'] = {'type': 'Polygon', 'coordinates': coords}
    elif coords is not None:
        features.append({
            'type': 'Feature',
            'properties': {
                'kecamatan_id': kecamatan_id,
                'nama_kecamatan': nama_kecamatan,
            },
            'geometry': {
                'type': 'Polygon',
                'coordinates': coords,
            },
        })

    geo['features'] = features
    _save_base_geojson(geo)


def _delete_geojson_feature(kecamatan_id: int) -> None:
    geo = _load_base_geojson()
    geo['features'] = [
        f for f in geo.get('features', [])
        if f.get('properties', {}).get('kecamatan_id') != kecamatan_id
    ]
    _save_base_geojson(geo)


# API CRUD — Tambah Kecamatan Baru (misal pemekaran wilayah)
@require_http_methods(['POST'])
def api_kecamatan_create(request):
    try:
        payload = json.loads(request.body.decode('utf-8'))
        nama = (payload.get('nama_kecamatan') or '').strip()
        if not nama:
            return JsonResponse({'error': 'Nama kecamatan wajib diisi.'}, status=400)

        laki = _to_int(payload.get('jumlah_penduduk_laki_laki'))
        perempuan = _to_int(payload.get('jumlah_penduduk_perempuan'))
        total_p = _to_int(payload.get('jumlah_penduduk'))
        if total_p is None and (laki is not None or perempuan is not None):
            total_p = (laki or 0) + (perempuan or 0)
        luas = _to_float(payload.get('luas_wilayah'))
        kepadatan = _to_int(payload.get('kepadatan_penduduk'))

        sd = _to_int(payload.get('jumlah_sd_mi'))
        smp = _to_int(payload.get('jumlah_smp_mts'))
        sma = _to_int(payload.get('jumlah_sma_ma_smk'))
        total_sek = _to_int(payload.get('jumlah_sekolah'))
        if total_sek is None and any(v is not None for v in (sd, smp, sma)):
            total_sek = (sd or 0) + (smp or 0) + (sma or 0)

        pra = _to_int(payload.get('pra_sejahtera'))
        s12 = _to_int(payload.get('sejahtera_i_ii'))
        s3 = _to_int(payload.get('sejahtera_iii_keatas'))
        bansos = _to_int(payload.get('penerima_bansos'))

        with transaction.atomic():
            max_id = Kecamatan.objects.aggregate(m=Max('kecamatan_id'))['m'] or 0
            new_id = max_id + 1
            kec = Kecamatan.objects.create(kecamatan_id=new_id, nama_kecamatan=nama)

            Demografi.objects.create(
                kecamatan=kec,
                jumlah_penduduk_laki_laki=laki,
                jumlah_penduduk_perempuan=perempuan,
                jumlah_penduduk_total=total_p,
                luas_wilayah_km2=luas,
                kepadatan_penduduk_jiwa_km2=kepadatan,
                tahun_penduduk=2023,
                tahun_luas_wilayah=2025,
                tahun_kepadatan=2023,
            )
            Pendidikan.objects.create(
                kecamatan=kec,
                jumlah_sd_mi=sd,
                jumlah_smp_mts=smp,
                jumlah_sma_ma_smk=sma,
                jumlah_sekolah_total=total_sek,
                tahun_data_sekolah='2025/2026',
            )
            Kesejahteraan.objects.create(
                kecamatan=kec,
                keluarga_pra_sejahtera_kk=pra,
                keluarga_sejahtera_golongan_i_ii_kk=s12,
                keluarga_sejahtera_golongan_iii_keatas_kk=s3,
                penerima_bansos_blts=bansos,
                tahun_data='2024 - 2025',
            )

        _sync_geojson_feature(new_id, nama, payload.get('polygon_coords'))
        return JsonResponse({'message': f'Kecamatan {nama} berhasil ditambahkan.', 'kecamatan_id': new_id}, status=201)
    except IntegrityError:
        return JsonResponse({'error': 'Nama kecamatan sudah ada di database.'}, status=409)
    except (ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({'error': f'Input tidak valid: {exc}'}, status=400)
    except DatabaseError as exc:
        return JsonResponse({'error': f'Kesalahan database: {exc}'}, status=503)


# API CRUD — Ubah Nama / Data Kecamatan
@require_http_methods(['PUT'])
def api_kecamatan_update(request, kecamatan_id: int):
    try:
        kec = Kecamatan.objects.filter(kecamatan_id=kecamatan_id).first()
        if not kec:
            return JsonResponse({'error': 'Kecamatan tidak ditemukan.'}, status=404)

        payload = json.loads(request.body.decode('utf-8'))
        nama = (payload.get('nama_kecamatan') or '').strip()
        if not nama:
            return JsonResponse({'error': 'Nama kecamatan wajib diisi.'}, status=400)

        laki = _to_int(payload.get('jumlah_penduduk_laki_laki'))
        perempuan = _to_int(payload.get('jumlah_penduduk_perempuan'))
        total_p = _to_int(payload.get('jumlah_penduduk'))
        if total_p is None and (laki is not None or perempuan is not None):
            total_p = (laki or 0) + (perempuan or 0)
        luas = _to_float(payload.get('luas_wilayah'))
        kepadatan = _to_int(payload.get('kepadatan_penduduk'))

        sd = _to_int(payload.get('jumlah_sd_mi'))
        smp = _to_int(payload.get('jumlah_smp_mts'))
        sma = _to_int(payload.get('jumlah_sma_ma_smk'))
        total_sek = _to_int(payload.get('jumlah_sekolah'))
        if total_sek is None and any(v is not None for v in (sd, smp, sma)):
            total_sek = (sd or 0) + (smp or 0) + (sma or 0)

        pra = _to_int(payload.get('pra_sejahtera'))
        s12 = _to_int(payload.get('sejahtera_i_ii'))
        s3 = _to_int(payload.get('sejahtera_iii_keatas'))
        bansos = _to_int(payload.get('penerima_bansos'))

        with transaction.atomic():
            kec.nama_kecamatan = nama
            kec.save(update_fields=['nama_kecamatan'])

            dem = Demografi.objects.filter(kecamatan=kec).first()
            if dem:
                dem.jumlah_penduduk_laki_laki = laki
                dem.jumlah_penduduk_perempuan = perempuan
                dem.jumlah_penduduk_total = total_p
                dem.luas_wilayah_km2 = luas
                dem.kepadatan_penduduk_jiwa_km2 = kepadatan
                dem.save()
            else:
                Demografi.objects.create(
                    kecamatan=kec,
                    jumlah_penduduk_laki_laki=laki,
                    jumlah_penduduk_perempuan=perempuan,
                    jumlah_penduduk_total=total_p,
                    luas_wilayah_km2=luas,
                    kepadatan_penduduk_jiwa_km2=kepadatan,
                    tahun_penduduk=2023,
                    tahun_luas_wilayah=2025,
                    tahun_kepadatan=2023,
                )

            pend = Pendidikan.objects.filter(kecamatan=kec).first()
            if pend:
                pend.jumlah_sd_mi = sd
                pend.jumlah_smp_mts = smp
                pend.jumlah_sma_ma_smk = sma
                pend.jumlah_sekolah_total = total_sek
                pend.save()
            else:
                Pendidikan.objects.create(
                    kecamatan=kec,
                    jumlah_sd_mi=sd,
                    jumlah_smp_mts=smp,
                    jumlah_sma_ma_smk=sma,
                    jumlah_sekolah_total=total_sek,
                    tahun_data_sekolah='2025/2026',
                )

            kes = Kesejahteraan.objects.filter(kecamatan=kec).first()
            if kes:
                kes.keluarga_pra_sejahtera_kk = pra
                kes.keluarga_sejahtera_golongan_i_ii_kk = s12
                kes.keluarga_sejahtera_golongan_iii_keatas_kk = s3
                kes.penerima_bansos_blts = bansos
                kes.save()
            else:
                Kesejahteraan.objects.create(
                    kecamatan=kec,
                    keluarga_pra_sejahtera_kk=pra,
                    keluarga_sejahtera_golongan_i_ii_kk=s12,
                    keluarga_sejahtera_golongan_iii_keatas_kk=s3,
                    penerima_bansos_blts=bansos,
                    tahun_data='2024 - 2025',
                )

        _sync_geojson_feature(kecamatan_id, nama, payload.get('polygon_coords'))
        return JsonResponse({'message': f'Kecamatan {nama} berhasil diperbarui.'})
    except IntegrityError:
        return JsonResponse({'error': 'Nama kecamatan sudah digunakan oleh kecamatan lain.'}, status=409)
    except (ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({'error': f'Input tidak valid: {exc}'}, status=400)
    except DatabaseError as exc:
        return JsonResponse({'error': f'Kesalahan database: {exc}'}, status=503)


# API CRUD — Hapus Kecamatan beserta data Demografi, Pendidikan, dan Kesejahteraan terkait
@require_http_methods(['DELETE'])
def api_kecamatan_delete(request, kecamatan_id: int):
    try:
        kec = Kecamatan.objects.filter(kecamatan_id=kecamatan_id).first()
        if not kec:
            return JsonResponse({'error': 'Kecamatan tidak ditemukan.'}, status=404)

        nama = kec.nama_kecamatan
        with transaction.atomic():
            Demografi.objects.filter(kecamatan=kec).delete()
            Pendidikan.objects.filter(kecamatan=kec).delete()
            Kesejahteraan.objects.filter(kecamatan=kec).delete()
            Ketenagakerjaan.objects.filter(kecamatan=kec).delete()
            kec.delete()

        _delete_geojson_feature(kecamatan_id)
        return JsonResponse({'message': f'Kecamatan {nama} berhasil dihapus.'})
    except DatabaseError as exc:
        return JsonResponse({'error': f'Gagal menghapus kecamatan: {exc}'}, status=503)
