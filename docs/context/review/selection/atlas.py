"""Render map data collected by maps.cjs. Usage: python atlas.py RAW_DIR OUTPUT.pdf"""
import json
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
import numpy as np

raw = Path(sys.argv[1])
ink = '#122f43'
paper = '#faf9f4'
ochre = '#ffcb54'
teal = '#126f63'
sea = '#174d6a'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'pdf.fonttype': 42, 'text.color': ink, 'pdf.compression': 9})
colors = ListedColormap(['#103755', '#164f70', '#28789a', '#77b4c3', '#eece94', '#bcc585', '#7aa271', '#577f61', '#755843'])
bounds = BoundaryNorm([-2, -.09, -.04, -.01, np.nextafter(0., 1.), .01, .04, .08, .15, 2], colors.N)

def panel(x, y, w, h, field):
    ax = fig.add_axes([x, y, w, h])
    ax.imshow(field, cmap=colors, norm=bounds, interpolation='none')
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color('#7494a1')
    return ax

def label(x, y, text, size=10, weight='normal', color=ink, **kwargs):
    fig.text(x, y, text, size=size, weight=weight, color=color, **kwargs)

def marker(color, name):
    return Line2D([], [], marker='o', markerfacecolor=color, markeredgecolor=ink,
                  markersize=6, linewidth=0, label=name)

with PdfPages(sys.argv[2], metadata={'Title':'Paths · Измеренный допуск миров', 'CreationDate':None}) as pdf:
    for position, seed in enumerate([2027808484, 1168653571, 1541067307, 2027109451], 1):
        m = json.loads((raw / f'{seed}.json').read_text())
        a, grid = m['admission'], m['grid']
        assert a['eligible'] and a['connected'] >= 30
        fig = plt.figure(figsize=(13, 8), facecolor=paper)
        label(.045, .93, 'PATHS    /    WORLDGEN V1     +     05-E2', 10, 'bold', teal)
        label(.954, .93, f'ГЕОГРАФИЧЕСКИЙ ДОПУСК      {position} / 4', 10, 'bold', teal, ha='right')
        label(.045, .853, f'Мир {seed}', 25, 'bold')
        note = 'Запрос 0   ·   принят с пятой попытки' if position == 1 else 'Положительный контроль C3   ·   первая попытка'
        if position == 4:
            note = 'Новая выборка   ·   запрос 2118533150   ·   попытка 22'
        label(.954, .862, note, 12, ha='right')
        label(.045, .776, 'Итоговая поверхность   /   256 × 128', 12, 'bold')
        label(.522, .776, f"Архипелаг   /   {grid['width']} × {grid['height']}", 12, 'bold')
        bed = np.array(m['bed']).reshape(m['height'], m['width'])
        ax = panel(.045, .384, .438, .37, bed)
        for core in m['cores']:
            mask = np.zeros(bed.size)
            mask[core] = 1
            ax.contour(np.pad(mask.reshape(bed.shape), 1), levels=[.5],
                       extent=(-1, bed.shape[1], -1, bed.shape[0]), colors='white', linewidths=.85)
        ax.add_patch(Rectangle((grid['originX'], grid['originY']), (grid['width']-1)/8, (grid['height']-1)/8,
                               fill=False, edgecolor=ochre, linewidth=1.35))
        ax.set_xlim(-.5, m['width']-.5)
        ax.set_ylim(m['height']-.5, -.5)
        w = grid['width']
        region = np.array(m['regional']).reshape(grid['height'], w)
        detail = panel(.522, .384, .433, .37, region)
        for link in m['waterNetwork']['links']:
            cells = np.array(link['waterPathCellIndices'])
            detail.plot(cells % w, cells // w, color='#d7f6ff', linewidth=.48, alpha=.9)
        for body in a['bodies']:
            if not body['landfall']:
                continue
            cell = body['landfall']['landCell']
            detail.scatter(cell % w, cell // w, s=12 if body['eligibleShape'] else 8,
                           facecolor=ochre if body['eligibleShape'] else '#e6f4f7',
                           edgecolor=ink, linewidth=.45, zorder=3)
        label(.045, .346, 'Белый контур — связное ядро опоры. Жёлтая рамка — окно архипелага.', 9)
        fig.legend(handles=[marker(ochre, 'Пригодная высадка'), marker('#e6f4f7', 'Транзит'),
                            Line2D([], [], color='#79afc9', label='Измеренная связь')],
                   loc='center left', bbox_to_anchor=(.515, .353), ncol=3, frameon=False, fontsize=9)
        label(.045, .267, 'Связная опора внутри каждого тела', 12, 'bold')
        for i, body in enumerate(a['continents']):
            n = body['landCells']
            patch = body['largestContinentalPatchCells']
            y = .211 - .045*i
            label(.045, y, f"Якорь {body['anchorCell']}     {patch} / {n} клеток", 10)
            label(.46, y, f'{100*patch/n:.1f} %'.replace('.', ','), 10, 'bold', teal, ha='right')
        label(.522, .267, 'Тела в крупнейшей морской компоненте', 12, 'bold')
        largest = max(a['seas'], key=lambda row: len(row['eligibleIds']))
        label(.522, .211, f"{a['connected']} пригодных при минимуме 30     ·     {len(largest['transitIds'])} транзитных", 11, 'bold', teal)
        label(.522, .166, f"Горных систем {len(a['mountains'])}     ·     Измеренных горловин {len(a['passages'])}", 10)
        label(.045, .089, 'Синий показывает глубину, зелёный и коричневый — высоту суши. Точки обозначают высадки, их размер условный. Масштаб окна меняется.', 9)
        label(.045, .045, f"worldgen-v1-c3     /     SHA-256  ·  поверхность {m['hashes'][0][:16]}     ·     регион {m['hashes'][1][:16]}", 8, color=teal)
        pdf.savefig(fig)
        plt.close(fig)
