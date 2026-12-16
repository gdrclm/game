"""Reproduce the sample crosswalk and citation paths for the fixed K4 pairs."""
from collections import Counter
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

import shapefile
from shapely import STRtree, box, geometry

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / 'primary-inputs.json').read_text())
DOI_TO_ID = {s['doi'].lower(): s['id'] for s in SOURCES
             if s['id'] != 'collins2003-crossref'}
FOCUS = (7, 26, 28, 30)
FOCUS_PAIRS = ((7, 28), (26, 28))


def require(valid, label):
    if not valid:
        raise ValueError(label)


def rows(name):
    with (HERE / ('primary-' + name + '.tsv')).open() as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def source_bytes(source, raw):
    kind = source['verifiedPayload']
    if kind == 'raw bytes':
        require(raw.startswith(b'%PDF-'), source['id'] + ' PDF')
        return raw, []
    if kind == 'Curtin pinned fields':
        record = json.loads(raw)
        fields = ('id', 'version', 'title', 'description', 'license',
                  'is_metadata_record', 'files', 'custom_fields')
        require(record['is_metadata_record'] and not record['files'], 'Curtin file list')
        return json.dumps({k: record[k] for k in fields}, ensure_ascii=False,
                          sort_keys=True).encode(), []
    require(kind == 'Crossref DOI and matching reference keys', 'unknown hash type')
    record = json.loads(raw)['message']
    refs = sorted([ref['key'], ref['DOI'].lower()] for ref in record.get('reference', [])
                  if ref.get('DOI', '').lower() in DOI_TO_ID)
    return json.dumps([record['DOI'].lower(), refs]).encode(), refs


def citation_paths(folder):
    # Johnson edges are from numbered references. Crossref edges are bibliographic
    # only. No sample use or independence is inferred from absence of a link.
    citations = [
        ['johnson2014', 'collins2005', 'p30 [26]'],
        ['johnson2014', 'whitehouse2001', 'p31 [61]'],
        ['johnson2014', 'kroner1996', 'p31 [62]'],
        ['kroner2000', 'kroner1996', 'p285 references'],
    ]
    for source in SOURCES:
        payload, refs = source_bytes(source, (folder / source['file']).read_bytes())
        require(hashlib.sha256(payload).hexdigest() == source['verifiedSha256'], source['id'])
        citing = DOI_TO_ID[source['doi'].lower()]
        citations.extend([citing, DOI_TO_ID[doi], ref] for ref, doi in refs)
    return citations


def coordinate(sample, direction):
    minutes = Decimal(sample[direction + 'Min'])
    degrees = Decimal(sample[direction + 'Deg'])
    require(0 <= minutes < 60 and degrees >= 0, 'invalid DDM')
    sign = -1 if direction == 'south' else 1
    half_place = Decimal(10) ** minutes.as_tuple().exponent / 2
    return float(sign * (degrees + minutes / 60)), float(half_place / 60)


def geolocate(folder):
    hashes = json.loads((HERE / 'hashes.json').read_text())
    for suffix in ('dbf', 'shp', 'shx', 'prj'):
        name = 'global_gprv.' + suffix
        require(hashlib.sha256((folder / name).read_bytes()).hexdigest() == hashes[name], name)
    db = shapefile.Reader(str(folder / 'global_gprv'))
    names = [row.prov_name for row in db.records()]
    pinned = {7: 'South Azania', 26: 'Mait Complex', 28: 'Antenanarivo Block', 30: 'Bemarivo Belt'}
    require(all(names[i] == n for i, n in pinned.items()), 'wrong DBF rows')
    polygons = [geometry.shape(s.__geo_interface__) for s in db.shapes()]
    tree = STRtree(polygons)
    prior = json.loads((HERE / 'reconstruction.json').read_text())['regions']
    mapped_profiles = {row[0]: [int(i), row[1], row[2]] for i, r in prior.items() for row in r['rows']}
    samples = {}
    for entry in rows('samples'):
        sample = entry['sample']
        require(sample not in samples, 'duplicate sample')
        lat, lat_half = coordinate(entry, 'south')
        lon, lon_half = coordinate(entry, 'east')
        require(-90 < lat < 0 and 0 < lon < 180, 'unexpected coordinate')
        point = geometry.Point(lon, lat)
        window = box(lon-lon_half, lat-lat_half, lon+lon_half, lat+lat_half)
        center_rows = sorted(int(i) for i in tree.query(point, predicate='intersects'))
        window_rows = sorted(int(i) for i in tree.query(window, predicate='intersects'))
        unique = (len(window_rows) == 1 and polygons[window_rows[0]].covers(window))
        cell = int(90-lat)*360 + int(180+lon)
        cell_box = box(int(180+lon)-180, 89-int(90-lat),
                       int(180+lon)-179, 90-int(90-lat))
        samples[sample] = dict(
            unit=entry['unit'], degreesMinutes=[entry[k] for k in
                ('southDeg', 'southMin', 'eastDeg', 'eastMin')], latLon=[lat, lon],
            printingHalfStep=[lat_half, lon_half],
            provinceAtCoordinate=[[i, names[i]] for i in center_rows],
            provinceUnderPrintPrecision=window_rows[0] if unique else None,
            cell=cell, priorProfile=mapped_profiles.get(cell) if cell_box.covers(window) else None,
        )
    return samples


def observations(samples):
    primary = []
    identifiers = set()
    for entry in rows('ages'):
        sample = entry['sample']
        require(sample in samples, 'missing coordinate record')
        entry['ma'], entry['errorMa'] = float(entry['ma']), float(entry['errorMa'])
        require(0 < entry['errorMa'] < entry['ma'], 'invalid age')
        key = 'kroner2000:' + sample + ':' + entry['method'] + ':' + entry['estimate']
        require(key not in identifiers, 'duplicate primary estimate')
        identifiers.add(key)
        primary.append(dict(id=key, source='kroner2000', **entry))
    reported = rows('reported')
    for entry in reported:
        require(entry['id'] not in identifiers, 'duplicate secondary record')
        identifiers.add(entry['id'])
        entry.update(ma=float(entry['ma']), errorMa=float(entry['errorMa']),
                     sample=None, latLon=None, province=None,
                     uncertaintyConvention=None)
    return primary, reported


def main(folder):
    citations = citation_paths(folder)
    samples = geolocate(folder)
    primary, reported = observations(samples)
    counts = Counter(s['provinceUnderPrintPrecision'] for s in samples.values())
    counts = {str(k): v for k, v in counts.items()}
    located = {i: [k for k, s in samples.items() if s['provinceUnderPrintPrecision'] == i]
               for i in FOCUS}
    unique_cells = {s['cell'] for s in samples.values()
                    if s['priorProfile'] and s['priorProfile'][2] == 'whole'}
    return dict(
        ageUnit='Ma', primarySource='kroner2000',
        methodLabels={'EV': 'single zircon 207Pb/206Pb evaporation',
                      'SH': 'SHRIMP II zircon U-Pb, estimate as reported'},
        citationFields=['citing', 'cited', 'locator'],
        citations=citations, samples=samples, primaryAges=primary, reportedAges=reported,
        regionalAndStructural=json.loads((HERE / 'primary-context.json').read_text()),
        counts=dict(samplesByProvinceAtPrintPrecision=counts,
                    sampleIDs=len(samples), primaryAgeEstimates=len(primary),
                    uniquePrintedCoordinates=len({tuple(s['latLon']) for s in samples.values()}),
                    reportedAgesWithoutSampleID=len(reported),
                    samplesInWholePriorProfiles=sum(s['priorProfile'] is not None
                        and s['priorProfile'][2] == 'whole' for s in samples.values()),
                    wholePriorProfileCells=sorted(unique_cells)),
        pairs=[dict(rows=pair, locatedPrimarySamples=[located[i] for i in pair],
                    hasTwoSidedEvidence=all(located[i] for i in pair)) for pair in FOCUS_PAIRS],
    )


if __name__ == '__main__':
    print(json.dumps(main(Path(sys.argv[1])), ensure_ascii=False, indent=1))
