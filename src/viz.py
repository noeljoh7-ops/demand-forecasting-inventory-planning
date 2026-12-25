"""Shared chart style and helpers."""
import matplotlib.pyplot as plt, matplotlib as mpl
from .common import OUT
BLUE, ORANGE, AQUA, INK, INK2, GRID, AXIS = '#257de0','#f47230','#00b894','#191919','#666666','#e7e7e7','#c2c2c2'
MUTED = '#b9bec5'
RAMP = mpl.colors.LinearSegmentedColormap.from_list('ramp', ['#eef6fe','#84b9f3','#257de0','#0e3d7e'])

def style():
    mpl.rcParams.update({'figure.facecolor':'white','axes.facecolor':'white','savefig.facecolor':'white','font.size':10,'text.color':INK,'axes.labelcolor':INK2,
        'xtick.color':INK2,'ytick.color':INK2,'axes.edgecolor':AXIS,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.color':GRID,'grid.linewidth':.8,
        'axes.axisbelow':True,'axes.titlesize':12,'axes.titleweight':'bold','axes.titlelocation':'left','lines.linewidth':2,'legend.frameon':False,'figure.dpi':110})

def finish(fig, name, folder='exploratory_analysis'):
    fig.tight_layout(); p = OUT/folder/f'{name}.png'; fig.savefig(p, dpi=150); return p

def hbar(ax, labels, values, fmt='{:.1f}', color=BLUE, highlight=None):
    cols = [ORANGE if highlight is not None and l == highlight else color for l in labels]
    b = ax.barh(range(len(labels)), values, color=cols, height=.65); ax.set_yticks(range(len(labels)), labels); ax.invert_yaxis(); ax.grid(axis='y', visible=False)
    for r, v in zip(b, values): ax.text(r.get_width(), r.get_y()+r.get_height()/2, ' '+fmt.format(v), va='center', color=INK, fontsize=9)
    ax.margins(x=.14)
