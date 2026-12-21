/* Reservoir mass uses the common cell area as unit area. 0 denotes the ocean. */
#include <math.h>
#include <string.h>

typedef struct {
    int a, b, entry, terminal, lo, hi, start, end, outlet;
    double cap, mass, passed;
} Node;

typedef struct {
    int cell, leaf;
    double dz, frac;
} Column;

/* In a previously solved subtree only descend the branch containing inlet.
   Excess at a saddle first fills the other side. Only then can heads join. */
static double fill(Node *tree, int id, int inlet, double input) {
    Node *node = tree + id;
    int a = node->a, b = node->b;
    if (a && (!inlet || node->mass < tree[a].cap + tree[b].cap)) {
        if (inlet && tree[inlet].lo >= tree[b].lo && tree[inlet].lo <= tree[b].hi) {
            int swap = a; a = b; b = swap;
        }
        double x = fill(tree, a, inlet, input);
        double y = inlet ? 0 : fill(tree, b, 0, 0);
        if (x > 0 && tree[b].mass < tree[b].cap) {
            tree[a].passed += fmin(x, tree[b].cap - tree[b].mass);
            x = fill(tree, b, tree[a].entry, x);
        }
        if (y > 0 && tree[a].mass < tree[a].cap) {
            tree[b].passed += fmin(y, tree[a].cap - tree[a].mass);
            y = fill(tree, a, tree[b].entry, y);
        }
        node->mass = tree[a].mass + tree[b].mass;
        input = x + y;
    }
    double excess = fmax(0., input - (node->cap - node->mass));
    node->mass = fmin(node->cap, node->mass + input);
    return excess;
}

/* Invert the piecewise-linear volume curve, using relative heights to
   retain small rain pulses even at high altitudes. */
static int spread(Node *tree, int id, Column *c, double *lake, double *film) {
    Node *node = tree + id;
    if (node->mass <= 0.) return 0;
    if (node->a && node->mass < tree[node->a].cap + tree[node->b].cap) {
        int left = spread(tree, node->a, c, lake, film);
        int right = spread(tree, node->b, c, lake, film);
        return left || right;
    }
    int start = node->start, k = start, expand = 0;
    double area = 0., remain = node->mass, level = 0.;
    for (; k < node->end; ++k) {
        double need = (c[k].dz - level) * area;
        if (need >= remain) break;
        remain -= need;
        area += c[k].frac;
        level = c[k].dz;
    }
    level += remain / area;
    remain = node->mass;
    for (int j = k-1; j > start; --j) {
        int cell = c[j].cell;
        lake[cell] = fmin(remain, (level - c[j].dz)*c[j].frac);
        remain -= lake[cell];
        expand |= lake[cell] > 0. && film[cell] > 0.;
    }
    lake[c[start].cell] = remain;
    return expand || film[c[start].cell] > 0.;
}

void route(Node *tree, int n, int leaves, Column *c, int *roots, int nr,
           double *lake, double *film, double *ocean, double *returned) {
    int expand;
    do {
        for (int i = 1; i < n; ++i) tree[i].mass = 0;
        for (int i = 1; i <= leaves; ++i) {
            int j = tree[i].terminal;
            tree[i].mass = film[j];
            film[j] = 0.;
        }
        /* Root columns partition all potentially inundated cells. */
        for (int r = 0; r < nr; ++r) {
            Node *node = tree + roots[r];
            for (int i = node->start; i < node->end; ++i) {
                int j = c[i].cell;
                if (lake[j] > 0.) {
                    tree[c[i].leaf].mass += lake[j] + film[j];
                    lake[j] = film[j] = 0.;
                }
            }
        }
        expand = 0;
        for (int r = 0; r < nr; ++r) {
            int id = roots[r];
            Node *node = tree + id;
            double excess = fill(tree, id, 0, 0.);
            node->passed += excess;
            if (node->entry) tree[node->entry].mass += excess;
            else {
                ocean[node->outlet] += excess;
                returned[node->outlet] += excess;
            }
            expand |= spread(tree, id, c, lake, film);
        }
    } while (expand);
}
