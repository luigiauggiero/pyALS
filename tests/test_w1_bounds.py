"""
Test di regressione per W1 (limiti delle variabili di AMOSA).

Contratto: pyAMOSA tratta upper_bound come limite ESCLUSO (random.randrange(lb, ub),
upper_point = ub - 1). pyALS deve quindi passare ub = numero di voci del catalogo,
altrimenti l'ultima voce non viene mai esplorata e le LUT con 2 voci restano esatte.

Uso, nel dev container:
    python3 /work/pyALS/tests/test_w1_bounds.py [config.json]
Default: /work/runs/dev/adder4/config.json (circuito piccolo, veloce).
Su V0 (ub = len - 1) la parte B fallisce; con il fix passa.
"""
import sys, random
sys.path.insert(0, "/work/pyALS")
import pyamosa
from multiprocessing import cpu_count

# ---------------------------------------------------------------- A. contratto di pyAMOSA
class Toy(pyamosa.Problem):
    def __init__(self, ub):
        pyamosa.Problem.__init__(self, len(ub), [pyamosa.Type.INTEGER] * len(ub), [0] * len(ub), ub, 1, 0)
    def evaluate(self, x, out):
        out["f"] = [sum(x)]

random.seed(0)
toy = Toy([2, 3, 1])
seen = [set() for _ in range(3)]
for _ in range(2000):
    for i, v in enumerate(toy.random_point()["x"]):
        seen[i].add(v)
assert seen == [{0, 1}, {0, 1, 2}, {0}], f"pyAMOSA random_point: valori {seen}"
assert toy.upper_point()["x"] == [1, 2, 0], f"pyAMOSA upper_point: {toy.upper_point()['x']}"
print("A. pyAMOSA: upper_bound e' un limite escluso (random_point, upper_point)  OK")

# ---------------------------------------------------------------- B. pyALS passa ub = numero di voci
from src.ConfigParser import ConfigParser
from src.MOP import MOP
from pyalslib import YosysHelper, ALSCatalog, ALSGraph, negate

conf = ConfigParser(sys.argv[1] if len(sys.argv) > 1 else "/work/runs/dev/adder4/config.json")
ys = YosysHelper(); ys.load_ghdl()
ys.read_sources(conf.source_hdl, conf.top_module)
ys.prep_design(conf.als_conf.cut_size)
graph = ALSGraph(ys.design)
catalog = ALSCatalog(conf.als_conf.lut_cache, conf.als_conf.solver).generate_catalog(
    ys.get_luts_set(), conf.als_conf.timeout, 1)
problem = MOP(conf.top_module, graph, None, catalog, conf.error_conf, conf.hw_conf, cpu_count())
problem.init()

lengths = []
for c in graph.get_cells():
    entries = [e for e in catalog if e[0]["spec"] == c["spec"] or negate(e[0]["spec"]) == c["spec"]]
    assert entries, f"nessuna voce di catalogo per la LUT {c['name']}"
    lengths.append(len(entries[0]))
ub = [int(v) for v in problem.upper_bound]
wrong = [(i, u, l) for i, (u, l) in enumerate(zip(ub, lengths)) if u != l]
assert not wrong, f"upper_bound diverso dal numero di voci (indice, ub, voci): {wrong[:10]}"
print(f"B. pyALS: upper_bound = numero di voci per tutte le {len(ub)} LUT  OK "
      f"(LUT con 2 voci: {lengths.count(2)})")

# ---------------------------------------------------------------- C. l'ultima voce e' raggiungibile e valida
top = problem.upper_point()
assert top["x"] == [l - 1 for l in lengths], "upper_point non seleziona l'ultima voce di ogni catalogo"
print(f"C. upper_point usa l'ultima voce di ogni LUT ed e' valutabile: f = {top['f']}  OK")
print("\nW1: tutti i test superati.")
