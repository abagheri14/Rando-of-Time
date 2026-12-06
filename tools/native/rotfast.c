/* _rotfast: the game file readers and writers the seed tools spend most of their time in, in C.

   Each function here gives exactly what its Python twin (tools/romtools.py, evfl.py, ainb.py, msbt.py,
   rando/parity/_astc.py) gives: the same values, types, float bits, dict order and bytes. Whenever the input is
   anything but a well-formed file (a short buffer, an index out of range, a type we don't know, nesting deeper than
   we go), it raises _rotfast.Fallback and the Python code does the work itself, so a bad file fails exactly the way
   it always did.

   Built by tools/native/build.py. Without the built module the tools run the Python code, just slower. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static PyObject *Fallback;
static PyObject *U32_t, *I64_t, *U64_t, *F64_t, *Bin_t, *HashDict_t;

#define MAX_DEPTH 200

static int fallback(const char *why)
{
    PyErr_SetString(Fallback, why);
    return -1;
}

/* BYML read */

typedef struct {
    const unsigned char *d;
    Py_ssize_t n;
    int big;
    PyObject *keys; /* list of str */
    PyObject *strs; /* list of str */
    int depth;
} Reader;

static int is_offset_type(unsigned t)
{
    switch (t) {
    case 0xC0: case 0xC1: case 0x20: case 0x21: case 0xD4: case 0xD5: case 0xD6: case 0xA1: case 0xA2:
        return 1;
    }
    return 0;
}

static int rd_u32(Reader *r, Py_ssize_t off, uint32_t *out)
{
    if (off < 0 || off + 4 > r->n) return fallback("u32 past the end");
    const unsigned char *p = r->d + off;
    *out = r->big ? ((uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3])
                  : ((uint32_t)p[3] << 24 | (uint32_t)p[2] << 16 | (uint32_t)p[1] << 8 | p[0]);
    return 0;
}

static int rd_u24(Reader *r, Py_ssize_t off, uint32_t *out)
{
    if (off < 0 || off + 3 > r->n) return fallback("u24 past the end");
    const unsigned char *p = r->d + off;
    *out = r->big ? ((uint32_t)p[0] << 16 | (uint32_t)p[1] << 8 | p[2])
                  : ((uint32_t)p[2] << 16 | (uint32_t)p[1] << 8 | p[0]);
    return 0;
}

static int rd_u64(Reader *r, Py_ssize_t off, uint64_t *out)
{
    if (off < 0 || off + 8 > r->n) return fallback("u64 past the end");
    const unsigned char *p = r->d + off;
    uint64_t v = 0;
    if (r->big)
        for (int i = 0; i < 8; i++) v = v << 8 | p[i];
    else
        for (int i = 7; i >= 0; i--) v = v << 8 | p[i];
    *out = v;
    return 0;
}

/* The 4 bytes of a 32-bit value as a float, the way struct's "<f" reads them back after "<I" packs them. */
static PyObject *f32_of(uint32_t v)
{
    unsigned char b[4] = {(unsigned char)v, (unsigned char)(v >> 8), (unsigned char)(v >> 16), (unsigned char)(v >> 24)};
    double x = PyFloat_Unpack4((const char *)b, 1);
    if (x == -1.0 && PyErr_Occurred()) return NULL;
    return PyFloat_FromDouble(x);
}

static PyObject *strtab(Reader *r, Py_ssize_t off)
{
    if (off < 0 || off >= r->n || r->d[off] != 0xC2) {
        fallback("string table");
        return NULL;
    }
    uint32_t n;
    if (rd_u24(r, off + 1, &n) < 0) return NULL;
    if (off + 4 + 4 * ((Py_ssize_t)n + 1) > r->n) {
        fallback("string table offsets");
        return NULL;
    }
    PyObject *list = PyList_New(n);
    if (!list) return NULL;
    for (uint32_t i = 0; i < n; i++) {
        uint32_t so;
        rd_u32(r, off + 4 + 4 * (Py_ssize_t)i, &so);
        Py_ssize_t start = off + so;
        const unsigned char *z = start < r->n ? memchr(r->d + start, 0, r->n - start) : NULL;
        if (!z) {
            Py_DECREF(list);
            fallback("string without its end");
            return NULL;
        }
        PyObject *s = PyUnicode_DecodeUTF8((const char *)r->d + start, z - (r->d + start), NULL);
        if (!s) {
            Py_DECREF(list);
            PyErr_Clear();
            fallback("string not UTF-8");
            return NULL;
        }
        PyList_SET_ITEM(list, i, s);
    }
    return list;
}

static PyObject *rd_dict(Reader *r, Py_ssize_t v);
static PyObject *rd_list(Reader *r, Py_ssize_t v);

static PyObject *str_at(Reader *r, uint32_t i)
{
    if ((Py_ssize_t)i >= PyList_GET_SIZE(r->strs)) {
        fallback("string index");
        return NULL;
    }
    PyObject *s = PyList_GET_ITEM(r->strs, i);
    Py_INCREF(s);
    return s;
}

static PyObject *wrap1(PyObject *type, PyObject *x)
{
    if (!x) return NULL;
    PyObject *o = PyObject_CallOneArg(type, x);
    Py_DECREF(x);
    return o;
}

typedef struct {
    uint32_t raw;
    uint32_t slot;
    PyObject *key; /* borrowed */
    unsigned type;
} Entry;

static int entry_cmp(const void *a, const void *b)
{
    const Entry *x = a, *y = b;
    if (x->raw != y->raw) return x->raw < y->raw ? -1 : 1;
    return x->slot < y->slot ? -1 : x->slot > y->slot;
}

static PyObject *rd_hash(Reader *r, unsigned t, Py_ssize_t v);

/* BymlReader._node */
static PyObject *rd_node(Reader *r, unsigned t, uint32_t v)
{
    switch (t) {
    case 0xC1: return rd_dict(r, v);
    case 0xC0: return rd_list(r, v);
    case 0xA0: return str_at(r, v);
    case 0xD1: return PyLong_FromLong((long)(int32_t)v);
    case 0xD2: return f32_of(v);
    case 0xD0: return PyBool_FromLong(v != 0);
    case 0xD3: return wrap1(U32_t, PyLong_FromUnsignedLong(v));
    case 0xD4: {
        uint64_t x;
        if (rd_u64(r, v, &x) < 0) return NULL;
        return wrap1(I64_t, PyLong_FromLongLong((long long)x));
    }
    case 0xD5: {
        uint64_t x;
        if (rd_u64(r, v, &x) < 0) return NULL;
        return wrap1(U64_t, PyLong_FromUnsignedLongLong(x));
    }
    case 0xD6: {
        if ((Py_ssize_t)v + 8 > r->n) {
            fallback("f64 past the end");
            return NULL;
        }
        double x = PyFloat_Unpack8((const char *)r->d + v, !r->big);
        if (x == -1.0 && PyErr_Occurred()) return NULL;
        return wrap1(F64_t, PyFloat_FromDouble(x));
    }
    case 0xFF: Py_RETURN_NONE;
    case 0xA1:
    case 0xA2: {
        uint32_t n, align = 0;
        if (rd_u32(r, v, &n) < 0) return NULL;
        if (t == 0xA2 && rd_u32(r, (Py_ssize_t)v + 4, &align) < 0) return NULL;
        /* a slice: past the end it's just shorter, like Python's */
        Py_ssize_t a = (Py_ssize_t)v + (t == 0xA1 ? 4 : 8), b = a + n;
        if (a > r->n) a = r->n;
        if (b > r->n) b = r->n;
        PyObject *data = PyBytes_FromStringAndSize((const char *)r->d + a, b - a);
        if (!data) return NULL;
        PyObject *o;
        if (t == 0xA1) {
            o = PyObject_CallOneArg(Bin_t, data);
        } else {
            PyObject *al = PyLong_FromUnsignedLong(align);
            o = al ? PyObject_CallFunctionObjArgs(Bin_t, data, al, NULL) : NULL;
            Py_XDECREF(al);
        }
        Py_DECREF(data);
        return o;
    }
    case 0x20:
    case 0x21: return rd_hash(r, t, v);
    }
    fallback("node type");
    return NULL;
}

static PyObject *rd_dict(Reader *r, Py_ssize_t v)
{
    if (++r->depth > MAX_DEPTH) {
        fallback("too deep");
        return NULL;
    }
    uint32_t n;
    if (rd_u24(r, v + 1, &n) < 0) return NULL;
    if (v + 4 + 8 * (Py_ssize_t)n > r->n) {
        fallback("dict entries past the end");
        return NULL;
    }
    PyObject *out = PyDict_New();
    if (!out) return NULL;
    Entry *offs = n ? PyMem_Malloc(sizeof(Entry) * n) : NULL;
    if (n && !offs) {
        Py_DECREF(out);
        return PyErr_NoMemory();
    }
    uint32_t no = 0;
    Py_ssize_t nkeys = PyList_GET_SIZE(r->keys);
    for (uint32_t i = 0; i < n; i++) {
        uint32_t kw, raw, ki;
        unsigned tt;
        rd_u32(r, v + 4 + 8 * (Py_ssize_t)i, &kw);
        rd_u32(r, v + 8 + 8 * (Py_ssize_t)i, &raw);
        if (r->big) {
            ki = kw >> 8;
            tt = kw & 0xFF;
        } else {
            ki = kw & 0xFFFFFF;
            tt = kw >> 24;
        }
        if ((Py_ssize_t)ki >= nkeys) {
            fallback("key index");
            goto fail;
        }
        PyObject *k = PyList_GET_ITEM(r->keys, ki), *x;
        if (is_offset_type(tt)) {
            offs[no].raw = raw;
            offs[no].slot = i;
            offs[no].key = k;
            offs[no].type = tt;
            no++;
            continue;
        }
        switch (tt) {
        case 0xA0: x = str_at(r, raw); break;
        case 0xD2: x = f32_of(raw); break;
        case 0xD1: x = PyLong_FromLong((long)(int32_t)raw); break;
        case 0xD0: x = PyBool_FromLong(raw != 0); break;
        default: x = rd_node(r, tt, raw);
        }
        if (!x) goto fail;
        int bad = PyDict_SetItem(out, k, x);
        Py_DECREF(x);
        if (bad) goto fail;
    }
    if (no > 1) qsort(offs, no, sizeof(Entry), entry_cmp);
    for (uint32_t j = 0; j < no; j++) {
        PyObject *x = offs[j].type == 0xC1 ? rd_dict(r, offs[j].raw)
                    : offs[j].type == 0xC0 ? rd_list(r, offs[j].raw)
                    : rd_node(r, offs[j].type, offs[j].raw);
        if (!x) goto fail;
        int bad = PyDict_SetItem(out, offs[j].key, x);
        Py_DECREF(x);
        if (bad) goto fail;
    }
    PyMem_Free(offs);
    r->depth--;
    return out;
fail:
    PyMem_Free(offs);
    Py_DECREF(out);
    return NULL;
}

static PyObject *rd_list(Reader *r, Py_ssize_t v)
{
    if (++r->depth > MAX_DEPTH) {
        fallback("too deep");
        return NULL;
    }
    uint32_t n;
    if (rd_u24(r, v + 1, &n) < 0) return NULL;
    Py_ssize_t types = v + 4, vo = v + 4 + (((Py_ssize_t)n + 3) & ~(Py_ssize_t)3);
    if (types + (Py_ssize_t)n > r->n || vo + 4 * (Py_ssize_t)n > r->n) {
        fallback("list past the end");
        return NULL;
    }
    PyObject *out = PyList_New(n);
    if (!out) return NULL;
    const unsigned char *ty = r->d + types;
    for (uint32_t i = 0; i < n; i++) {
        uint32_t x;
        rd_u32(r, vo + 4 * (Py_ssize_t)i, &x);
        unsigned t = ty[i];
        PyObject *o;
        /* every value comes out as _node gives it (the all-alike fast paths in Python give the same values) */
        switch (t) {
        case 0xA0: o = str_at(r, x); break;
        case 0xD1: o = PyLong_FromLong((long)(int32_t)x); break;
        case 0xD2: o = f32_of(x); break;
        case 0xD0: o = PyBool_FromLong(x != 0); break;
        case 0xC1: o = rd_dict(r, x); break;
        case 0xC0: o = rd_list(r, x); break;
        default: o = rd_node(r, t, x);
        }
        if (!o) {
            Py_DECREF(out);
            return NULL;
        }
        PyList_SET_ITEM(out, i, o);
    }
    r->depth--;
    return out;
}

typedef struct {
    uint32_t raw;
    uint32_t slot;
    uint64_t hash;
    unsigned type;
} HEntry;

static int hentry_cmp(const void *a, const void *b)
{
    const HEntry *x = a, *y = b;
    if (x->raw != y->raw) return x->raw < y->raw ? -1 : 1;
    return x->slot < y->slot ? -1 : x->slot > y->slot;
}

static PyObject *rd_hash(Reader *r, unsigned t, Py_ssize_t v)
{
    if (++r->depth > MAX_DEPTH) {
        fallback("too deep");
        return NULL;
    }
    uint32_t n;
    if (rd_u24(r, v + 1, &n) < 0) return NULL;
    Py_ssize_t esz = t == 0x20 ? 8 : 12, types_off = v + 4 + (Py_ssize_t)n * esz;
    if (types_off + (Py_ssize_t)n > r->n) {
        fallback("hash dict past the end");
        return NULL;
    }
    HEntry *e = n ? PyMem_Malloc(sizeof(HEntry) * n) : NULL;
    if (n && !e) return PyErr_NoMemory();
    uint32_t ni = 0, no = 0;
    /* layout order: inline values first (slot order), then the rest by offset, then slot */
    for (uint32_t pass = 0; pass < 2; pass++) {
        for (uint32_t i = 0; i < n; i++) {
            unsigned tt = r->d[types_off + i];
            if (is_offset_type(tt) != (int)pass) continue;
            Py_ssize_t p = v + 4 + (Py_ssize_t)i * esz;
            HEntry *h = &e[pass ? ni + no : ni];
            if (t == 0x20) {
                uint32_t h32;
                rd_u32(r, p, &h32);
                h->hash = h32;
            } else {
                rd_u64(r, p, &h->hash);
            }
            rd_u32(r, p + esz - 4, &h->raw);
            h->slot = i;
            h->type = tt;
            if (pass) no++; else ni++;
        }
    }
    if (no > 1) qsort(e + ni, no, sizeof(HEntry), hentry_cmp);
    PyObject *d = PyDict_New();
    if (!d) goto fail;
    for (uint32_t j = 0; j < ni + no; j++) {
        PyObject *k = t == 0x20 ? PyLong_FromUnsignedLong((unsigned long)e[j].hash)
                                : PyLong_FromUnsignedLongLong(e[j].hash);
        if (!k) goto fail;
        PyObject *x = rd_node(r, e[j].type, e[j].raw);
        if (!x) {
            Py_DECREF(k);
            goto fail;
        }
        int bad = PyDict_SetItem(d, k, x);
        Py_DECREF(k);
        Py_DECREF(x);
        if (bad) goto fail;
    }
    PyMem_Free(e);
    e = NULL;
    PyObject *args = PyTuple_Pack(1, d), *kw = Py_BuildValue("{s:i}", "bits", t == 0x20 ? 32 : 64);
    PyObject *o = args && kw ? PyObject_Call(HashDict_t, args, kw) : NULL;
    Py_XDECREF(args);
    Py_XDECREF(kw);
    Py_DECREF(d);
    r->depth--;
    return o;
fail:
    PyMem_Free(e);
    Py_XDECREF(d);
    return NULL;
}

/* byml_load(data) -> (big, version, root). Raises Fallback for anything BymlReader would read differently or refuse. */
static PyObject *byml_load(PyObject *self, PyObject *arg)
{
    Py_buffer buf;
    if (PyObject_GetBuffer(arg, &buf, PyBUF_SIMPLE) < 0) return NULL;
    Reader r = {buf.buf, buf.len, 0, NULL, NULL, 0};
    PyObject *root = NULL, *res = NULL;
    /* A level file is a million new objects: the cyclic GC would walk the growing tree over and over, which was
       half the time. Nothing here can make a cycle, and values don't depend on when the GC runs. */
    int gc_was = PyGC_Disable();
    if (r.n < 16 || !((r.d[0] == 'Y' && r.d[1] == 'B') || (r.d[0] == 'B' && r.d[1] == 'Y'))) {
        fallback("header");
        goto done;
    }
    r.big = r.d[0] == 'B';
    unsigned version = r.big ? (r.d[2] << 8 | r.d[3]) : (r.d[3] << 8 | r.d[2]);
    uint32_t keys_off, strs_off, root_off;
    rd_u32(&r, 4, &keys_off);
    rd_u32(&r, 8, &strs_off);
    rd_u32(&r, 12, &root_off);
    r.keys = keys_off ? strtab(&r, keys_off) : PyList_New(0);
    if (!r.keys) goto done;
    r.strs = strs_off ? strtab(&r, strs_off) : PyList_New(0);
    if (!r.strs) goto done;
    if (!root_off) {
        root = Py_None;
        Py_INCREF(root);
    } else {
        if ((Py_ssize_t)root_off >= r.n) {
            fallback("root");
            goto done;
        }
        root = rd_node(&r, r.d[root_off], root_off);
        if (!root) goto done;
    }
    res = Py_BuildValue("(OIO)", r.big ? Py_True : Py_False, version, root);
done:
    Py_XDECREF(root);
    Py_XDECREF(r.keys);
    Py_XDECREF(r.strs);
    PyBuffer_Release(&buf);
    if (gc_was) PyGC_Enable();
    return res;
}

/* BYML write: romtools.byml_dump, step for step */

typedef struct {
    unsigned char *p;
    Py_ssize_t len, cap;
} Buf;

static int buf_grow(Buf *b, Py_ssize_t need)
{
    if (b->len + need <= b->cap) return 0;
    Py_ssize_t cap = b->cap ? b->cap : 4096;
    while (cap < b->len + need) cap *= 2;
    unsigned char *p = PyMem_Realloc(b->p, cap);
    if (!p) {
        PyErr_NoMemory();
        return -1;
    }
    b->p = p;
    b->cap = cap;
    return 0;
}

static int buf_put(Buf *b, const void *src, Py_ssize_t n)
{
    if (buf_grow(b, n) < 0) return -1;
    memcpy(b->p + b->len, src, n);
    b->len += n;
    return 0;
}

static int buf_zeros(Buf *b, Py_ssize_t n)
{
    if (buf_grow(b, n) < 0) return -1;
    memset(b->p + b->len, 0, n);
    b->len += n;
    return 0;
}

static int buf_align4(Buf *b)
{
    return b->len % 4 ? buf_zeros(b, 4 - b->len % 4) : 0;
}

static void put_u32_at(unsigned char *p, uint32_t v, int big)
{
    if (big) {
        p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = (unsigned char)v;
    } else {
        p[0] = (unsigned char)v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24;
    }
}

static void put_u64_at(unsigned char *p, uint64_t v, int big)
{
    for (int i = 0; i < 8; i++) p[big ? 7 - i : i] = (unsigned char)(v >> (8 * i));
}

static int buf_u32(Buf *b, uint32_t v, int big)
{
    if (buf_grow(b, 4) < 0) return -1;
    put_u32_at(b->p + b->len, v, big);
    b->len += 4;
    return 0;
}

static int buf_hdr(Buf *b, unsigned t, Py_ssize_t n, int big)
{
    if (n >= 0x1000000) return fallback("container too big");
    unsigned char h[4] = {(unsigned char)t, 0, 0, 0};
    if (big) {
        h[1] = (unsigned char)(n >> 16); h[2] = (unsigned char)(n >> 8); h[3] = (unsigned char)n;
    } else {
        h[1] = (unsigned char)n; h[2] = (unsigned char)(n >> 8); h[3] = (unsigned char)(n >> 16);
    }
    return buf_put(b, h, 4);
}

/* A uint64 -> int64 map, open addressing (keys: object addresses, or structure hashes). */
typedef struct {
    uint64_t *keys;
    int64_t *vals;
    Py_ssize_t cap, n;
} Map;

static uint64_t mix64(uint64_t x)
{
    x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33;
    return x;
}

static int map_init(Map *m, Py_ssize_t cap)
{
    m->cap = 64;
    while (m->cap < cap * 2) m->cap *= 2;
    m->n = 0;
    m->keys = PyMem_Calloc(m->cap, sizeof(uint64_t));
    m->vals = PyMem_Malloc(m->cap * sizeof(int64_t));
    if (!m->keys || !m->vals) {
        PyErr_NoMemory();
        return -1;
    }
    return 0;
}

static void map_free(Map *m)
{
    PyMem_Free(m->keys);
    PyMem_Free(m->vals);
}

/* A slot holds key + 1, so 0 means empty. No key is UINT64_MAX: they're object addresses and 63-bit hashes. */
static int64_t *map_slot(Map *m, uint64_t key, int add)
{
    uint64_t k = key + 1, i = mix64(key) & (m->cap - 1);
    while (m->keys[i]) {
        if (m->keys[i] == k) return &m->vals[i];
        i = (i + 1) & (m->cap - 1);
    }
    if (!add) return NULL;
    if ((m->n + 1) * 2 > m->cap) {
        Map g;
        if (map_init(&g, m->cap) < 0) return NULL;
        for (Py_ssize_t j = 0; j < m->cap; j++)
            if (m->keys[j]) {
                uint64_t kk = m->keys[j] - 1, ii = mix64(kk) & (g.cap - 1);
                while (g.keys[ii]) ii = (ii + 1) & (g.cap - 1);
                g.keys[ii] = m->keys[j];
                g.vals[ii] = m->vals[j];
            }
        g.n = m->n;
        map_free(m);
        *m = g;
        return map_slot(m, key, 1);
    }
    m->keys[i] = k;
    m->vals[i] = -1;
    m->n++;
    return &m->vals[i];
}

/* A container's frozen form: its type and its parts, each (key, tag, value). Two containers are equal exactly when
   these are (byml_dump's freeze: nested tuples compare equal). key: a dict's key index, a hash dict's hash, 0 in a list;
   tag 0: a container (value = its id), else a leaf's type (value = its string index, 32-bit pattern, or for 64-bit
   values and blobs the offset they were written at, which is one per distinct value). */
typedef struct {
    uint64_t key;
    uint64_t val;
    uint32_t tag;
} Part;

typedef struct {
    unsigned t;
    Py_ssize_t n, at; /* parts[at:at+n] in the arena */
    uint64_t hash;
} Frozen;

typedef struct {
    int big;
    Buf out;
    PyObject *key_idx;  /* dict key -> its index in the key table (None while collecting) */
    PyObject *str_idx;  /* dict string -> its index in the string table */
    PyObject *bigs;     /* list of (type, value) in traversal order */
    PyObject *big_off;  /* dict big_key -> offset */
    Map ident;          /* object address -> frozen id (freeze's memo) */
    Map bigs_by_obj;    /* object address -> offset of its 64-bit value or blob */
    Map interned;       /* structure hash -> first frozen id with it (chains through `next`) */
    Frozen *fz;
    int64_t *next;      /* next frozen id with the same hash, or -1 */
    int64_t *written;   /* frozen id -> offset, or -1 */
    Py_ssize_t nfz, capfz;
    Part *arena;
    Py_ssize_t narena, caparena;
    int depth;
} Writer;

/* _type_of for exactly the classes byml_dump knows; anything else (a subclass of another kind, an object that isn't
   a BYML value) gets 0 and the Python writer takes over. */
static unsigned type_of(PyObject *v)
{
    PyTypeObject *t = Py_TYPE(v);
    if (t == &PyBool_Type) return 0xD0;
    if (t == &PyUnicode_Type) return 0xA0;
    if (v == Py_None) return 0xFF;
    if (t == &PyDict_Type) return 0xC1;
    if (t == &PyList_Type) return 0xC0;
    if (t == &PyLong_Type) return 0xD1;
    if (t == &PyFloat_Type) return 0xD2;
    if ((PyObject *)t == U32_t) return 0xD3;
    if ((PyObject *)t == I64_t) return 0xD4;
    if ((PyObject *)t == U64_t) return 0xD5;
    if ((PyObject *)t == F64_t) return 0xD6;
    if ((PyObject *)t == HashDict_t) {
        PyObject *bits = PyObject_GetAttrString(v, "bits");
        if (!bits) {
            PyErr_Clear();
            return 0;
        }
        int eq = PyObject_RichCompareBool(bits, PyLong_FromLong(32) /* small int, cached */, Py_EQ);
        Py_DECREF(bits);
        if (eq < 0) {
            PyErr_Clear();
            return 0;
        }
        return eq ? 0x20 : 0x21;
    }
    if ((PyObject *)t == Bin_t) {
        PyObject *al = PyObject_GetAttrString(v, "align");
        if (!al) {
            PyErr_Clear();
            return 0;
        }
        unsigned r = al == Py_None ? 0xA1 : 0xA2;
        Py_DECREF(al);
        return r;
    }
    return 0;
}

static int is_container(unsigned t)
{
    return t == 0xC0 || t == 0xC1 || t == 0x20 || t == 0x21;
}

static int is_big(unsigned t)
{
    return t == 0xD4 || t == 0xD5 || t == 0xD6 || t == 0xA1 || t == 0xA2;
}

/* collect: the keys, the strings and the 64-bit values and blobs (in traversal order) */
static int collect(Writer *w, PyObject *v, unsigned t)
{
    if (++w->depth > MAX_DEPTH) return fallback("too deep");
    if (t == 0xC1 || t == 0x20 || t == 0x21) {
        if (t == 0xC1) {
            PyObject *k;
            Py_ssize_t pos = 0;
            while (PyDict_Next(v, &pos, &k, NULL)) {
                if (Py_TYPE(k) != &PyUnicode_Type) return fallback("dict key isn't a str");
                if (PyDict_SetItem(w->key_idx, k, Py_None) < 0) return -1;
            }
        }
        PyObject *x;
        Py_ssize_t pos = 0;
        while (PyDict_Next(v, &pos, NULL, &x)) {
            unsigned tx = type_of(x);
            if (!tx) return fallback("value type");
            if (tx == 0xA0) {
                if (PyDict_SetItem(w->str_idx, x, Py_None) < 0) return -1;
            } else if (is_container(tx)) {
                if (collect(w, x, tx) < 0) return -1;
            } else if (is_big(tx)) {
                PyObject *e = Py_BuildValue("(IO)", tx, x);
                if (!e || PyList_Append(w->bigs, e) < 0) {
                    Py_XDECREF(e);
                    return -1;
                }
                Py_DECREF(e);
            }
        }
    } else if (t == 0xC0) {
        Py_ssize_t n = PyList_GET_SIZE(v);
        for (Py_ssize_t i = 0; i < n; i++) {
            PyObject *x = PyList_GET_ITEM(v, i);
            unsigned tx = type_of(x);
            if (!tx) return fallback("value type");
            if (tx == 0xA0) {
                if (PyDict_SetItem(w->str_idx, x, Py_None) < 0) return -1;
            } else if (is_container(tx)) {
                if (collect(w, x, tx) < 0) return -1;
            } else if (is_big(tx)) {
                PyObject *e = Py_BuildValue("(IO)", tx, x);
                if (!e || PyList_Append(w->bigs, e) < 0) {
                    Py_XDECREF(e);
                    return -1;
                }
                Py_DECREF(e);
            }
        }
    } else {
        return fallback("root isn't a container");
    }
    w->depth--;
    return 0;
}

typedef struct {
    const char *s;
    Py_ssize_t n;
    PyObject *o;
} Str;

static int str_cmp(const void *a, const void *b)
{
    const Str *x = a, *y = b;
    Py_ssize_t n = x->n < y->n ? x->n : y->n;
    int c = memcmp(x->s, y->s, n);
    if (c) return c;
    return x->n < y->n ? -1 : x->n > y->n;
}

/* a string table (_strtab_bytes) of idx's strings sorted by their UTF-8 bytes; then idx maps each to its index */
static int strtab_write(Writer *w, PyObject *idx, Py_ssize_t *off)
{
    Py_ssize_t n = PyDict_GET_SIZE(idx);
    if (!n) {
        *off = 0;
        return 0;
    }
    Str *a = PyMem_Malloc(sizeof(Str) * n);
    if (!a) {
        PyErr_NoMemory();
        return -1;
    }
    Py_ssize_t i = 0, pos = 0;
    PyObject *k;
    while (PyDict_Next(idx, &pos, &k, NULL)) {
        a[i].s = PyUnicode_AsUTF8AndSize(k, &a[i].n);
        if (!a[i].s) {
            PyMem_Free(a);
            PyErr_Clear();
            return fallback("string not UTF-8");
        }
        a[i].o = k;
        i++;
    }
    qsort(a, n, sizeof(Str), str_cmp);
    *off = w->out.len;
    int rc = -1;
    if (buf_hdr(&w->out, 0xC2, n, w->big) < 0) goto done;
    Py_ssize_t head = 4 + 4 * (n + 1), body = 0;
    for (i = 0; i <= n; i++) {
        if (head + body > 0xFFFFFFFF) {
            fallback("string table too big");
            goto done;
        }
        if (buf_u32(&w->out, (uint32_t)(head + body), w->big) < 0) goto done;
        if (i < n) body += a[i].n + 1;
    }
    for (i = 0; i < n; i++) {
        if (buf_put(&w->out, a[i].s, a[i].n) < 0 || buf_zeros(&w->out, 1) < 0) goto done;
        PyObject *iv = PyLong_FromSsize_t(i);
        if (!iv || PyDict_SetItem(idx, a[i].o, iv) < 0) {
            Py_XDECREF(iv);
            goto done;
        }
        Py_DECREF(iv);
    }
    rc = buf_align4(&w->out);
done:
    PyMem_Free(a);
    return rc;
}

/* big_key(t, v): (t, its 8 bytes in the file's order) or (t, bytes(v), v.align) */
static PyObject *big_key(Writer *w, unsigned t, PyObject *v, unsigned char eight[8])
{
    if (t == 0xD4 || t == 0xD5) {
        uint64_t u;
        int overflow = 0;
        if (t == 0xD4) {
            long long s = PyLong_AsLongLongAndOverflow(v, &overflow);
            if (s == -1 && PyErr_Occurred()) {
                PyErr_Clear();
                fallback("int64");
                return NULL;
            }
            u = (uint64_t)s;
        } else {
            u = PyLong_AsUnsignedLongLong(v);
            if (u == (uint64_t)-1 && PyErr_Occurred()) {
                PyErr_Clear();
                fallback("uint64");
                return NULL;
            }
        }
        if (overflow) {
            fallback("int64 range");
            return NULL;
        }
        put_u64_at(eight, u, w->big);
        return Py_BuildValue("(Iy#)", t, (const char *)eight, (Py_ssize_t)8);
    }
    if (t == 0xD6) {
        double x = PyFloat_AsDouble(v);
        if (x == -1.0 && PyErr_Occurred()) {
            PyErr_Clear();
            fallback("f64");
            return NULL;
        }
        if (PyFloat_Pack8(x, (char *)eight, !w->big) < 0) {
            PyErr_Clear();
            fallback("f64 pack");
            return NULL;
        }
        return Py_BuildValue("(Iy#)", t, (const char *)eight, (Py_ssize_t)8);
    }
    PyObject *al = PyObject_GetAttrString(v, "align");
    if (!al) {
        PyErr_Clear();
        fallback("blob align");
        return NULL;
    }
    PyObject *raw = PyBytes_FromStringAndSize(PyBytes_AS_STRING(v), PyBytes_GET_SIZE(v));
    PyObject *k = raw ? PyTuple_Pack(3, PyLong_FromLong(t) /* small int, cached */, raw, al) : NULL;
    Py_XDECREF(raw);
    Py_DECREF(al);
    return k;
}

static int write_bigs(Writer *w)
{
    Py_ssize_t n = PyList_GET_SIZE(w->bigs);
    for (Py_ssize_t i = 0; i < n; i++) {
        PyObject *e = PyList_GET_ITEM(w->bigs, i);
        unsigned t = (unsigned)PyLong_AsUnsignedLong(PyTuple_GET_ITEM(e, 0));
        PyObject *v = PyTuple_GET_ITEM(e, 1);
        unsigned char eight[8];
        PyObject *k = big_key(w, t, v, eight);
        if (!k) return -1;
        PyObject *have = PyDict_GetItemWithError(w->big_off, k);
        Py_ssize_t at;
        if (have) {
            at = PyLong_AsSsize_t(have);
        } else {
            if (PyErr_Occurred()) {
                Py_DECREF(k);
                return -1;
            }
            if (t == 0xD4 || t == 0xD5 || t == 0xD6) {
                if (buf_align4(&w->out) < 0) goto fail;
                at = w->out.len;
                if (buf_put(&w->out, eight, 8) < 0) goto fail;
            } else {
                Py_ssize_t len = PyBytes_GET_SIZE(v);
                if (len > 0xFFFFFFFF) {
                    fallback("blob too big");
                    goto fail;
                }
                at = w->out.len;
                if (buf_u32(&w->out, (uint32_t)len, w->big) < 0) goto fail;
                if (t == 0xA2) {
                    PyObject *al = PyObject_GetAttrString(v, "align");
                    if (!al) goto fail;
                    if (Py_TYPE(al) != &PyLong_Type) {
                        Py_DECREF(al);
                        fallback("align isn't an int");
                        goto fail;
                    }
                    unsigned long long a = PyLong_AsUnsignedLongLong(al);
                    Py_DECREF(al);
                    if (a == (unsigned long long)-1 && PyErr_Occurred()) {
                        PyErr_Clear();
                        fallback("align range");
                        goto fail;
                    }
                    if (a > 0xFFFFFFFFULL) {
                        fallback("align range");
                        goto fail;
                    }
                    if (buf_u32(&w->out, (uint32_t)a, w->big) < 0) goto fail;
                }
                if (buf_put(&w->out, PyBytes_AS_STRING(v), len) < 0) goto fail;
            }
            if (at > 0xFFFFFFFF) {
                fallback("offset too big");
                goto fail;
            }
            PyObject *o = PyLong_FromSsize_t(at);
            if (!o || PyDict_SetItem(w->big_off, k, o) < 0) {
                Py_XDECREF(o);
                goto fail;
            }
            Py_DECREF(o);
        }
        Py_DECREF(k);
        int64_t *slot = map_slot(&w->bigs_by_obj, (uint64_t)(uintptr_t)v, 1);
        if (!slot) return -1;
        *slot = at;
        continue;
    fail:
        Py_DECREF(k);
        return -1;
    }
    return buf_align4(&w->out);
}

static int64_t big_offset(Writer *w, PyObject *v)
{
    int64_t *slot = map_slot(&w->bigs_by_obj, (uint64_t)(uintptr_t)v, 0);
    if (!slot) {
        fallback("64-bit value not collected");
        return -1;
    }
    return *slot;
}

static int str_index(PyObject *idx, PyObject *s, uint32_t *out)
{
    PyObject *i = PyDict_GetItemWithError(idx, s);
    if (!i) {
        if (!PyErr_Occurred()) fallback("string not collected");
        return -1;
    }
    *out = (uint32_t)PyLong_AsUnsignedLong(i);
    return 0;
}

/* A leaf's part (freeze's (type, value) tuples) and its 32-bit entry value (byml_dump's value()): the same reading
   serves both. */
static int leaf(Writer *w, unsigned t, PyObject *x, uint64_t *part, uint32_t *word)
{
    switch (t) {
    case 0xA0: {
        uint32_t i;
        if (str_index(w->str_idx, x, &i) < 0) return -1;
        *part = i;
        *word = i;
        return 0;
    }
    case 0xD0:
        *part = *word = x == Py_True;
        return 0;
    case 0xFF:
        *part = *word = 0;
        return 0;
    case 0xD1: {
        int overflow;
        long long v = PyLong_AsLongLongAndOverflow(x, &overflow);
        if (overflow || v < INT32_MIN || v > INT32_MAX) return fallback("int32 range");
        if (v == -1 && PyErr_Occurred()) return -1;
        *part = (uint64_t)(uint32_t)(int32_t)v;
        *word = (uint32_t)(int32_t)v;
        return 0;
    }
    case 0xD3: {
        int overflow;
        long long v = PyLong_AsLongLongAndOverflow(x, &overflow);
        if (overflow || v < 0 || v > 0xFFFFFFFFLL) return fallback("uint32 range");
        if (v == -1 && PyErr_Occurred()) return -1;
        *part = (uint64_t)v;
        *word = (uint32_t)v;
        return 0;
    }
    case 0xD2: {
        unsigned char b[4];
        double v = PyFloat_AS_DOUBLE(x);
        if (PyFloat_Pack4(v, (char *)b, 1) < 0) {
            PyErr_Clear();
            return fallback("float32 range");
        }
        uint32_t bits = (uint32_t)b[0] | (uint32_t)b[1] << 8 | (uint32_t)b[2] << 16 | (uint32_t)b[3] << 24;
        *part = bits;
        *word = bits;
        return 0;
    }
    default: {  /* 64-bit values and blobs: equal ones were written once, so their offset stands for them */
        int64_t at = big_offset(w, x);
        if (at < 0) return -1;
        *part = (uint64_t)at;
        *word = (uint32_t)at;
        return 0;
    }
    }
}

static int64_t freeze(Writer *w, PyObject *v, unsigned t);

static int arena_push(Writer *w, Part p)
{
    if (w->narena == w->caparena) {
        Py_ssize_t cap = w->caparena ? w->caparena * 2 : 4096;
        Part *a = PyMem_Realloc(w->arena, cap * sizeof(Part));
        if (!a) {
            PyErr_NoMemory();
            return -1;
        }
        w->arena = a;
        w->caparena = cap;
    }
    w->arena[w->narena++] = p;
    return 0;
}

static int part_of(Writer *w, PyObject *x, uint64_t key, Part *p)
{
    unsigned tx = type_of(x);
    if (!tx) return fallback("value type");
    p->key = key;
    if (is_container(tx)) {
        int64_t id = freeze(w, x, tx);
        if (id < 0) return -1;
        p->tag = 0;
        p->val = (uint64_t)id;
        return 0;
    }
    uint32_t word;
    p->tag = tx;
    return leaf(w, tx, x, &p->val, &word);
}

typedef struct {
    uint64_t sort;
    PyObject *key, *val;
} Item;

static int item_cmp(const void *a, const void *b)
{
    const Item *x = a, *y = b;
    return x->sort < y->sort ? -1 : x->sort > y->sort;
}

/* a dict's entries in byml_dump's sorted order: by key bytes (= key table index) or by hash */
static Item *sorted_items(Writer *w, PyObject *v, unsigned t, Py_ssize_t *n)
{
    *n = PyDict_GET_SIZE(v);
    Item *it = PyMem_Malloc(sizeof(Item) * (*n ? *n : 1));
    if (!it) {
        PyErr_NoMemory();
        return NULL;
    }
    Py_ssize_t pos = 0, i = 0;
    PyObject *k, *x;
    while (PyDict_Next(v, &pos, &k, &x)) {
        it[i].key = k;
        it[i].val = x;
        if (t == 0xC1) {
            uint32_t ki;
            if (str_index(w->key_idx, k, &ki) < 0) goto fail;
            it[i].sort = ki;
        } else {
            if (Py_TYPE(k) != &PyLong_Type) {
                fallback("hash key isn't an int");
                goto fail;
            }
            unsigned long long h = PyLong_AsUnsignedLongLong(k);
            if (h == (unsigned long long)-1 && PyErr_Occurred()) {
                PyErr_Clear();
                fallback("hash key range");
                goto fail;
            }
            if (t == 0x20 && h > 0xFFFFFFFFULL) {
                fallback("hash key range");
                goto fail;
            }
            it[i].sort = h;
        }
        i++;
    }
    if (*n > 1) qsort(it, *n, sizeof(Item), item_cmp);
    return it;
fail:
    PyMem_Free(it);
    return NULL;
}

static uint64_t parts_hash(unsigned t, const Part *p, Py_ssize_t n)
{
    uint64_t h = mix64(t * 0x9E3779B97F4A7C15ULL + (uint64_t)n);
    for (Py_ssize_t i = 0; i < n; i++)
        h = mix64(h ^ mix64(p[i].key * 0x9E3779B97F4A7C15ULL + p[i].tag) ^ (p[i].val + 0x632BE59BD9B4E019ULL));
    return h >> 1;  /* never UINT64_MAX (see map_slot) */
}

/* freeze: the container's id, the same for every container whose contents are equal */
static int64_t freeze(Writer *w, PyObject *v, unsigned t)
{
    int64_t *memo = map_slot(&w->ident, (uint64_t)(uintptr_t)v, 1);
    if (!memo) return -1;
    if (*memo >= 0) return *memo;
    if (++w->depth > MAX_DEPTH) return fallback("too deep");
    /* the parts go to a scratch array first: freezing a child adds the child's own parts to the arena meanwhile */
    Py_ssize_t n = t == 0xC0 ? PyList_GET_SIZE(v) : PyDict_GET_SIZE(v);
    Part *tmp = PyMem_Malloc(sizeof(Part) * (n ? n : 1));
    if (!tmp) {
        PyErr_NoMemory();
        return -1;
    }
    if (t == 0xC0) {
        for (Py_ssize_t i = 0; i < n; i++)
            if (part_of(w, PyList_GET_ITEM(v, i), 0, &tmp[i]) < 0) goto fail;
    } else {
        Py_ssize_t m;
        Item *it = sorted_items(w, v, t, &m);
        if (!it) goto fail;
        for (Py_ssize_t i = 0; i < m; i++)
            if (part_of(w, it[i].val, it[i].sort, &tmp[i]) < 0) {
                PyMem_Free(it);
                goto fail;
            }
        PyMem_Free(it);
    }
    w->depth--;
    uint64_t h = parts_hash(t, tmp, n);
    int64_t *head = map_slot(&w->interned, h, 1);
    if (!head) goto fail;
    for (int64_t id = *head; id >= 0; id = w->next[id]) {
        Frozen *f = &w->fz[id];
        if (f->t == t && f->n == n) {
            Py_ssize_t i = 0;
            for (; i < n; i++) {
                const Part *a = &w->arena[f->at + i], *b = &tmp[i];
                if (a->key != b->key || a->tag != b->tag || a->val != b->val) break;
            }
            if (i == n) {  /* an equal one is kept already */
                PyMem_Free(tmp);
                /* the memo slot may have moved while the children grew the map: look it up again */
                int64_t *m2 = map_slot(&w->ident, (uint64_t)(uintptr_t)v, 1);
                if (!m2) return -1;
                *m2 = id;
                return id;
            }
        }
    }
    Py_ssize_t at = w->narena;
    for (Py_ssize_t i = 0; i < n; i++)
        if (arena_push(w, tmp[i]) < 0) goto fail;
    PyMem_Free(tmp);
    if (w->nfz == w->capfz) {
        Py_ssize_t cap = w->capfz ? w->capfz * 2 : 1024;
        Frozen *f = PyMem_Realloc(w->fz, cap * sizeof(Frozen));
        int64_t *nx = f ? PyMem_Realloc(w->next, cap * sizeof(int64_t)) : NULL;
        int64_t *wr = nx ? PyMem_Realloc(w->written, cap * sizeof(int64_t)) : NULL;
        if (f) w->fz = f;
        if (nx) w->next = nx;
        if (!wr) {
            PyErr_NoMemory();
            return -1;
        }
        w->written = wr;
        w->capfz = cap;
    }
    int64_t id = w->nfz++;
    w->fz[id].t = t;
    w->fz[id].n = n;
    w->fz[id].at = at;
    w->fz[id].hash = h;
    head = map_slot(&w->interned, h, 1);
    if (!head) return -1;  /* (tmp is freed already) */
    w->next[id] = *head;
    *head = id;
    w->written[id] = -1;
    int64_t *m2 = map_slot(&w->ident, (uint64_t)(uintptr_t)v, 1);
    if (!m2) return -1;
    *m2 = id;
    return id;
fail:
    PyMem_Free(tmp);
    return -1;
}

static int64_t emit(Writer *w, PyObject *v, unsigned t);

/* the entry value of a child: a container's offset (written now if it's new), else the leaf's word */
static int child_word(Writer *w, PyObject *x, unsigned tx, uint32_t *word)
{
    if (is_container(tx)) {
        int64_t off = emit(w, x, tx);
        if (off < 0) return -1;
        if (off > 0xFFFFFFFF) return fallback("offset too big");
        *word = (uint32_t)off;
        return 0;
    }
    uint64_t part;
    return leaf(w, tx, x, &part, word);
}

static int64_t emit(Writer *w, PyObject *v, unsigned t)
{
    int64_t id = freeze(w, v, t);
    if (id < 0) return -1;
    if (w->written[id] >= 0) return w->written[id];
    if (++w->depth > MAX_DEPTH) return fallback("too deep");
    Buf *o = &w->out;
    int64_t start = o->len;
    w->written[id] = start;
    if (t == 0xC0) {
        Py_ssize_t n = PyList_GET_SIZE(v);
        if (buf_hdr(o, 0xC0, n, w->big) < 0) return -1;
        unsigned char *types = PyMem_Malloc(n ? n : 1);
        if (!types) {
            PyErr_NoMemory();
            return -1;
        }
        for (Py_ssize_t i = 0; i < n; i++) types[i] = (unsigned char)type_of(PyList_GET_ITEM(v, i));
        int bad = buf_put(o, types, n) < 0 || buf_align4(o) < 0;
        Py_ssize_t slots = o->len;
        bad = bad || buf_zeros(o, 4 * n) < 0;
        for (Py_ssize_t i = 0; !bad && i < n; i++) {
            uint32_t word;
            if (child_word(w, PyList_GET_ITEM(v, i), types[i], &word) < 0) bad = 1;
            else put_u32_at(o->p + slots + 4 * i, word, w->big);
        }
        PyMem_Free(types);
        if (bad) return -1;
    } else {
        Py_ssize_t n;
        Item *it = sorted_items(w, v, t, &n);
        if (!it) return -1;
        Py_ssize_t esz = t == 0x21 ? 12 : 8;
        int bad = buf_hdr(o, t, n, w->big) < 0;
        Py_ssize_t slots = o->len;
        bad = bad || buf_zeros(o, esz * n) < 0;
        if (!bad && t != 0xC1) {
            for (Py_ssize_t i = 0; !bad && i < n; i++) {
                unsigned char tb = (unsigned char)type_of(it[i].val);
                bad = buf_put(o, &tb, 1) < 0;
            }
            bad = bad || buf_align4(o) < 0;
        }
        /* children are laid out in insertion order, entries in sorted order */
        Py_ssize_t pos = 0;
        PyObject *k, *x;
        while (!bad && PyDict_Next(v, &pos, &k, &x)) {
            unsigned tx = type_of(x);
            if (is_container(tx) && emit(w, x, tx) < 0) bad = 1;
        }
        for (Py_ssize_t i = 0; !bad && i < n; i++) {
            unsigned tx = type_of(it[i].val);
            uint32_t word;
            if (child_word(w, it[i].val, tx, &word) < 0) {
                bad = 1;
                break;
            }
            unsigned char *p = o->p + slots + esz * i;
            if (t == 0xC1) {
                uint32_t ki = (uint32_t)it[i].sort;
                put_u32_at(p, w->big ? (ki << 8 | tx) : (ki | (uint32_t)tx << 24), w->big);
                put_u32_at(p + 4, word, w->big);
            } else if (t == 0x20) {
                put_u32_at(p, (uint32_t)it[i].sort, w->big);
                put_u32_at(p + 4, word, w->big);
            } else {
                put_u64_at(p, it[i].sort, w->big);
                put_u32_at(p + 8, word, w->big);
            }
        }
        PyMem_Free(it);
        if (bad) return -1;
    }
    w->depth--;
    return start;
}

/* byml_dump(root, version, big) -> bytes */
static PyObject *byml_dump(PyObject *self, PyObject *args)
{
    PyObject *root, *version_o, *big_o;
    if (!PyArg_ParseTuple(args, "OOO", &root, &version_o, &big_o)) return NULL;
    long version = Py_TYPE(version_o) == &PyLong_Type ? PyLong_AsLong(version_o) : -1;
    if (version < 0 || version > 0xFFFF) {
        PyErr_Clear();
        fallback("version");
        return NULL;
    }
    int big = PyObject_IsTrue(big_o);
    if (big < 0) {
        PyErr_Clear();
        fallback("big");
        return NULL;
    }
    Writer w;
    memset(&w, 0, sizeof w);
    w.big = big;
    PyObject *res = NULL;
    w.key_idx = PyDict_New();
    w.str_idx = PyDict_New();
    w.bigs = PyList_New(0);
    w.big_off = PyDict_New();
    if (!w.key_idx || !w.str_idx || !w.bigs || !w.big_off) goto done;
    if (map_init(&w.ident, 1024) < 0 || map_init(&w.bigs_by_obj, 64) < 0 || map_init(&w.interned, 1024) < 0) goto done;
    unsigned rt = root == Py_None ? 0 : type_of(root);
    if (root != Py_None) {
        if (!is_container(rt)) {
            fallback("root isn't a container");
            goto done;
        }
        if (collect(&w, root, rt) < 0) goto done;
        w.depth = 0;
    }
    if (PyDict_GET_SIZE(w.key_idx) > 0x1000000) {
        fallback("too many keys");
        goto done;
    }
    if (buf_zeros(&w.out, 16) < 0) goto done;
    Py_ssize_t keys_off, strs_off;
    if (strtab_write(&w, w.key_idx, &keys_off) < 0) goto done;
    if (strtab_write(&w, w.str_idx, &strs_off) < 0) goto done;
    if (write_bigs(&w) < 0) goto done;
    int64_t root_off = 0;
    if (root != Py_None) {
        root_off = emit(&w, root, rt);
        if (root_off < 0) goto done;
    }
    if (keys_off > 0xFFFFFFFF || strs_off > 0xFFFFFFFF || root_off > 0xFFFFFFFF) {
        fallback("offset too big");
        goto done;
    }
    unsigned char *h = w.out.p;
    h[0] = big ? 'B' : 'Y';
    h[1] = big ? 'Y' : 'B';
    if (big) {
        h[2] = (unsigned char)(version >> 8); h[3] = (unsigned char)version;
    } else {
        h[2] = (unsigned char)version; h[3] = (unsigned char)(version >> 8);
    }
    put_u32_at(h + 4, (uint32_t)keys_off, big);
    put_u32_at(h + 8, (uint32_t)strs_off, big);
    put_u32_at(h + 12, (uint32_t)root_off, big);
    res = PyBytes_FromStringAndSize((const char *)w.out.p, w.out.len);
done:
    /* Anything that went wrong besides running out of memory goes back to the Python writer, which then fails (or
       not) its own way: this one never raises an error that one wouldn't. */
    if (!res && PyErr_Occurred() && !PyErr_ExceptionMatches(Fallback) && !PyErr_ExceptionMatches(PyExc_MemoryError)) {
        PyErr_Clear();
        fallback("error");
    }
    Py_XDECREF(w.key_idx);
    Py_XDECREF(w.str_idx);
    Py_XDECREF(w.bigs);
    Py_XDECREF(w.big_off);
    map_free(&w.ident);
    map_free(&w.bigs_by_obj);
    map_free(&w.interned);
    PyMem_Free(w.fz);
    PyMem_Free(w.next);
    PyMem_Free(w.written);
    PyMem_Free(w.arena);
    PyMem_Free(w.out.p);
    return res;
}

/* EVFL read: evfl.Evfl's parse, step for step (same dicts, same key order, the same pointer and string slots in the
   order the Python reader records them) */

/* Pointers past the end of the file all read as this: every read at it (plus a small offset) is out of range, the way
   the Python reader fails on the real value, and adding offsets to it never wraps around. Pointers are only ever kept
   in the result after something was read at them, so the value itself never shows. */
#define EV_FAR ((uint64_t)1 << 62)

enum {
    K_AT, K_SLOT, K_SLOTS, K_TYPE, K_VALUE, K_RAW, K_ITEMS, K_PARENT_SLOT, K_NAME, K_ACTORS, K_EVENTS, K_ENTRY_POINTS,
    K_IDX, K_NEXT, K_ACTOR, K_ACTION, K_PARAMS, K_QUERY, K_CASES, K_JOIN, K_FORKS, K_FLOWCHART, K_ENTRY_POINT, K_HASH,
    K_MAIN, K_SUB_FLOW_EVENTS, K_VARIABLES, K_SUB_NAME, K_ARGUMENT, K_ACTIONS, K_QUERIES, K_ENTRY_POINT_IDX, K_CUT,
    K_DURATION, K_CLIPS, K_ONESHOTS, K_SUBTIMELINES, K_CUTS, K_START, K_TIME, K_COUNT,
    V_CONTAINER, V_ARGUMENT, V_STRING, V_WSTRING, V_STRING_ARRAY, V_INT, V_BOOL, V_FLOAT, V_INT_ARRAY, V_BOOL_ARRAY,
    V_FLOAT_ARRAY, V_ACTOR,
    E_ACTION, E_SWITCH, E_FORK, E_JOIN, E_SUBFLOW, E_SUBFLOW_SWITCH, E_TYPE6,
    NK
};

static const char *const K_TEXT[NK] = {
    "@", "slot", "slots", "type", "value", "raw", "items", "parent_slot", "name", "actors", "events", "entry_points",
    "idx", "next", "actor", "action", "params", "query", "cases", "join", "forks", "flowchart", "entry_point", "hash",
    "main", "sub_flow_events", "variables", "sub_name", "argument", "actions", "queries", "entry_point_idx", "cut",
    "duration", "clips", "oneshots", "subtimelines", "cuts", "start", "time", "count",
    "container", "argument", "string", "wstring", "string_array", "int", "bool", "float", "int_array", "bool_array",
    "float_array", "actor",
    "action", "switch", "fork", "join", "subflow", "subflow_switch", "type6",
};

static PyObject *K[NK];

static int ev_keys(void)
{
    for (int i = 0; i < NK; i++) {
        if (K[i]) continue;
        K[i] = PyUnicode_InternFromString(K_TEXT[i]);
        if (!K[i]) return -1;
    }
    return 0;
}

typedef struct {
    const unsigned char *d;
    uint64_t n;
    PyObject *ptr_slots;  /* set */
    PyObject *str_slots;  /* dict */
    int depth;
} Ev;

static int ev_in(Ev *e, uint64_t o, uint64_t size)
{
    if (o > e->n || size > e->n - o) return fallback("evfl: read out of range");
    return 0;
}

static int ev_u8(Ev *e, uint64_t o, unsigned *v)
{
    if (ev_in(e, o, 1) < 0) return -1;
    *v = e->d[o];
    return 0;
}

static int ev_u16(Ev *e, uint64_t o, unsigned *v)
{
    if (ev_in(e, o, 2) < 0) return -1;
    *v = e->d[o] | (unsigned)e->d[o + 1] << 8;
    return 0;
}

static int ev_u32(Ev *e, uint64_t o, uint32_t *v)
{
    if (ev_in(e, o, 4) < 0) return -1;
    const unsigned char *p = e->d + o;
    *v = (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
    return 0;
}

/* ptr(slot): the pointer, and the slot recorded */
static int ev_ptr(Ev *e, uint64_t slot, uint64_t *v)
{
    if (ev_in(e, slot, 8) < 0) return -1;
    uint64_t x = 0;
    for (int i = 7; i >= 0; i--) x = x << 8 | e->d[slot + i];
    PyObject *s = PyLong_FromUnsignedLongLong(slot);
    if (!s) return -1;
    int r = PySet_Add(e->ptr_slots, s);
    Py_DECREF(s);
    if (r < 0) return -1;
    *v = x > e->n ? EV_FAR : x;
    return 0;
}

/* sptr(slot): the string it points to (None for a null pointer), recorded in str_slots */
static PyObject *ev_sptr(Ev *e, uint64_t slot)
{
    uint64_t p;
    if (ev_ptr(e, slot, &p) < 0) return NULL;
    if (!p) Py_RETURN_NONE;
    unsigned len;
    if (ev_u16(e, p, &len) < 0) return NULL;
    uint64_t a = p + 2, b = a + len;  /* a slice: cut at the end of the file */
    if (b > e->n) b = e->n;
    PyObject *s = PyUnicode_DecodeUTF8((const char *)e->d + a, (Py_ssize_t)(b - a), NULL);
    if (!s) return NULL;
    PyObject *k = PyLong_FromUnsignedLongLong(slot);
    if (!k || PyDict_SetItem(e->str_slots, k, s) < 0) {
        Py_XDECREF(k);
        Py_DECREF(s);
        return NULL;
    }
    Py_DECREF(k);
    return s;
}

/* d[key] = value, value's reference taken over (NULL: an error already set) */
static int put(PyObject *d, int key, PyObject *v)
{
    if (!v) return -1;
    int r = PyDict_SetItem(d, K[key], v);
    Py_DECREF(v);
    return r;
}

static PyObject *u64o(uint64_t v) { return PyLong_FromUnsignedLongLong(v); }

static PyObject *ev_u16o(Ev *e, uint64_t o)
{
    unsigned v;
    return ev_u16(e, o, &v) < 0 ? NULL : PyLong_FromLong(v);
}

static PyObject *ev_u32o(Ev *e, uint64_t o)
{
    uint32_t v;
    return ev_u32(e, o, &v) < 0 ? NULL : PyLong_FromUnsignedLong(v);
}

static PyObject *ev_i32o(Ev *e, uint64_t o)
{
    uint32_t v;
    return ev_u32(e, o, &v) < 0 ? NULL : PyLong_FromLong((int32_t)v);
}

static PyObject *ev_f32o(Ev *e, uint64_t o)
{
    if (ev_in(e, o, 4) < 0) return NULL;
    double x = PyFloat_Unpack4((const char *)e->d + o, 1);
    if (x == -1.0 && PyErr_Occurred()) return NULL;
    return PyFloat_FromDouble(x);
}

/* dict_at(p): the names of a DIC (the root entry's is read, not kept) */
static PyObject *ev_dict_at(Ev *e, uint64_t p)
{
    PyObject *out = PyList_New(0);
    if (!out || !p) return out;
    if (ev_in(e, p, 4) < 0 || memcmp(e->d + p, "DIC ", 4) != 0) {
        Py_DECREF(out);
        PyErr_Clear();
        fallback("evfl: no DIC");
        return NULL;
    }
    uint32_t n;
    if (ev_u32(e, p + 4, &n) < 0) goto fail;
    for (uint64_t i = 0; i <= n; i++) {
        PyObject *s = ev_sptr(e, p + 16 + 16 * i);
        if (!s) goto fail;
        if (i && PyList_Append(out, s) < 0) {
            Py_DECREF(s);
            goto fail;
        }
        Py_DECREF(s);
    }
    return out;
fail:
    Py_DECREF(out);
    return NULL;
}

static PyObject *ev_container(Ev *e, uint64_t p);

/* a list of n items made by f(e, base + step * i) */
static PyObject *ev_list(Ev *e, PyObject *(*f)(Ev *, uint64_t), uint64_t base, uint64_t step, uint64_t n)
{
    PyObject *l = PyList_New((Py_ssize_t)n);
    if (!l) return NULL;
    for (uint64_t i = 0; i < n; i++) {
        PyObject *x = f(e, base + step * i);
        if (!x) {
            Py_DECREF(l);
            return NULL;
        }
        PyList_SET_ITEM(l, (Py_ssize_t)i, x);
    }
    return l;
}

static PyObject *ev_bool_o(Ev *e, uint64_t o)
{
    uint32_t v;
    if (ev_u32(e, o, &v) < 0) return NULL;
    return PyBool_FromLong(v != 0);
}

static PyObject *ev_container_at(Ev *e, uint64_t slot)
{
    uint64_t p;
    if (ev_ptr(e, slot, &p) < 0) return NULL;
    return ev_container(e, p);
}

static PyObject *ev_container(Ev *e, uint64_t p)
{
    if (!p) Py_RETURN_NONE;
    unsigned t, n;
    if (ev_u8(e, p, &t) < 0 || ev_u16(e, p + 2, &n) < 0) return NULL;
    if (++e->depth > MAX_DEPTH) {
        fallback("evfl: too deep");
        return NULL;
    }
    PyObject *c = PyDict_New();
    if (!c) return NULL;
    uint64_t v = p + 0x10;
    if (put(c, K_AT, u64o(p)) < 0) goto fail;
    if (t == 1) {  /* T_CONT */
        uint64_t np;
        if (ev_ptr(e, p + 8, &np) < 0) goto fail;
        PyObject *names = ev_dict_at(e, np);
        if (!names) goto fail;
        PyObject *items = PyDict_New();
        if (!items) {
            Py_DECREF(names);
            goto fail;
        }
        for (unsigned i = 0; i < n; i++) {
            uint64_t slot = p + 0x10 + 8 * (uint64_t)i;
            PyObject *child = ev_container_at(e, slot);
            if (!child) goto cfail;
            if (child != Py_None && put(child, K_PARENT_SLOT, u64o(slot)) < 0) {
                Py_DECREF(child);
                goto cfail;
            }
            if ((Py_ssize_t)i >= PyList_GET_SIZE(names)) {
                Py_DECREF(child);
                fallback("evfl: fewer names than items");
                goto cfail;
            }
            int r = PyDict_SetItem(items, PyList_GET_ITEM(names, i), child);
            Py_DECREF(child);
            if (r < 0) goto cfail;
        }
        Py_DECREF(names);
        if (put(c, K_TYPE, Py_NewRef(K[V_CONTAINER])) < 0 || put(c, K_ITEMS, items) < 0) goto fail;
        e->depth--;
        return c;
    cfail:
        Py_DECREF(names);
        Py_DECREF(items);
        goto fail;
    }
    switch (t) {
    case 0: case 5: case 6:  /* T_ARG, T_STR, T_WSTR */
        if (put(c, K_SLOT, u64o(v)) < 0) goto fail;
        if (put(c, K_TYPE, Py_NewRef(K[t == 0 ? V_ARGUMENT : t == 5 ? V_STRING : V_WSTRING])) < 0) goto fail;
        if (put(c, K_VALUE, ev_sptr(e, v)) < 0) goto fail;
        break;
    case 10: case 11: {  /* T_STRS, T_WSTRS */
        PyObject *slots = PyList_New(n);
        if (!slots) goto fail;
        for (unsigned i = 0; i < n; i++) {
            PyObject *x = u64o(v + 8 * (uint64_t)i);
            if (!x) {
                Py_DECREF(slots);
                goto fail;
            }
            PyList_SET_ITEM(slots, i, x);
        }
        if (put(c, K_SLOTS, slots) < 0) goto fail;
        if (put(c, K_TYPE, Py_NewRef(K[V_STRING_ARRAY])) < 0) goto fail;
        if (put(c, K_VALUE, ev_list(e, ev_sptr, v, 8, n)) < 0) goto fail;
        break;
    }
    case 2:  /* T_INT */
        if (put(c, K_SLOT, u64o(v)) < 0 || put(c, K_TYPE, Py_NewRef(K[V_INT])) < 0 ||
            put(c, K_VALUE, ev_i32o(e, v)) < 0) goto fail;
        break;
    case 3:  /* T_BOOL */
        if (put(c, K_SLOT, u64o(v)) < 0 || put(c, K_TYPE, Py_NewRef(K[V_BOOL])) < 0 ||
            put(c, K_VALUE, ev_bool_o(e, v)) < 0 || put(c, K_RAW, ev_u32o(e, v)) < 0) goto fail;
        break;
    case 4:  /* T_FLOAT */
        if (put(c, K_SLOT, u64o(v)) < 0 || put(c, K_TYPE, Py_NewRef(K[V_FLOAT])) < 0 ||
            put(c, K_VALUE, ev_f32o(e, v)) < 0) goto fail;
        break;
    case 7:  /* T_INTS */
        if (put(c, K_TYPE, Py_NewRef(K[V_INT_ARRAY])) < 0 || put(c, K_VALUE, ev_list(e, ev_i32o, v, 4, n)) < 0)
            goto fail;
        break;
    case 8:  /* T_BOOLS */
        if (put(c, K_TYPE, Py_NewRef(K[V_BOOL_ARRAY])) < 0 || put(c, K_VALUE, ev_list(e, ev_bool_o, v, 4, n)) < 0)
            goto fail;
        break;
    case 9:  /* T_FLOATS */
        if (put(c, K_SLOT, u64o(v)) < 0 || put(c, K_TYPE, Py_NewRef(K[V_FLOAT_ARRAY])) < 0 ||
            put(c, K_VALUE, ev_list(e, ev_f32o, v, 4, n)) < 0) goto fail;
        break;
    case 12: {  /* T_ACTOR */
        PyObject *slots = Py_BuildValue("[KK]", (unsigned long long)v, (unsigned long long)(v + 8));
        if (put(c, K_SLOTS, slots) < 0 || put(c, K_TYPE, Py_NewRef(K[V_ACTOR])) < 0) goto fail;
        PyObject *a = ev_sptr(e, v);
        if (!a) goto fail;
        PyObject *b = ev_sptr(e, v + 8);
        if (!b) {
            Py_DECREF(a);
            goto fail;
        }
        PyObject *l = PyList_New(2);
        if (!l) {
            Py_DECREF(a);
            Py_DECREF(b);
            goto fail;
        }
        PyList_SET_ITEM(l, 0, a);
        PyList_SET_ITEM(l, 1, b);
        if (put(c, K_VALUE, l) < 0) goto fail;
        break;
    }
    default:
        fallback("evfl: container item type");
        goto fail;
    }
    e->depth--;
    return c;
fail:
    Py_DECREF(c);
    return NULL;
}

static PyObject *ev_actor(Ev *e, uint64_t a)
{
    unsigned na, nq;
    uint64_t act_p, qry_p;
    if (ev_u16(e, a + 0x30, &na) < 0 || ev_u16(e, a + 0x32, &nq) < 0) return NULL;
    if (ev_ptr(e, a + 0x18, &act_p) < 0 || ev_ptr(e, a + 0x20, &qry_p) < 0) return NULL;
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    unsigned cut;
    if (put(r, K_AT, u64o(a)) < 0 || put(r, K_NAME, ev_sptr(e, a)) < 0 || put(r, K_SUB_NAME, ev_sptr(e, a + 8)) < 0 ||
        put(r, K_ARGUMENT, ev_sptr(e, a + 0x10)) < 0 || put(r, K_ACTIONS, ev_list(e, ev_sptr, act_p, 8, na)) < 0 ||
        put(r, K_QUERIES, ev_list(e, ev_sptr, qry_p, 8, nq)) < 0 ||
        put(r, K_PARAMS, ev_container_at(e, a + 0x28)) < 0 || put(r, K_ENTRY_POINT_IDX, ev_u16o(e, a + 0x34)) < 0 ||
        ev_u8(e, a + 0x36, &cut) < 0 || put(r, K_CUT, PyLong_FromLong(cut)) < 0) {
        Py_DECREF(r);
        return NULL;
    }
    return r;
}

static PyObject *ev_case(Ev *e, uint64_t c)
{
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (put(r, K_AT, u64o(c)) < 0 || put(r, K_VALUE, ev_u32o(e, c)) < 0 || put(r, K_NEXT, ev_u16o(e, c + 4)) < 0) {
        Py_DECREF(r);
        return NULL;
    }
    return r;
}

static PyObject *ev_vardef(Ev *e, uint64_t p)
{
    unsigned n, t;
    if (ev_u16(e, p + 8, &n) < 0 || ev_u16(e, p + 0x0A, &t) < 0) return NULL;
    if (n > 1 || t == 7 || t == 8 || t == 9) {
        uint64_t unused;
        if (ev_ptr(e, p, &unused) < 0) return NULL;
    }
    char hex[17];
    static const char digits[] = "0123456789abcdef";
    for (int i = 0; i < 8; i++) {
        hex[2 * i] = digits[e->d[p + i] >> 4];
        hex[2 * i + 1] = digits[e->d[p + i] & 15];
    }
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (put(r, K_AT, u64o(p)) < 0 || put(r, K_TYPE, PyLong_FromLong(t)) < 0 ||
        put(r, K_COUNT, PyLong_FromLong(n)) < 0 || put(r, K_RAW, PyUnicode_FromStringAndSize(hex, 16)) < 0) {
        Py_DECREF(r);
        return NULL;
    }
    return r;
}

static int ev_magic(Ev *e, uint64_t p, const char *m)
{
    if (p > e->n || e->n - p < 4 || memcmp(e->d + p, m, 4) != 0) return fallback("evfl: bad magic");
    return 0;
}

static PyObject *ev_event(Ev *e, uint64_t ev, unsigned i)
{
    unsigned t;
    if (ev_u8(e, ev + 8, &t) < 0) return NULL;
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (put(r, K_AT, u64o(ev)) < 0 || put(r, K_IDX, PyLong_FromLong(i)) < 0 || put(r, K_NAME, ev_sptr(e, ev)) < 0)
        goto fail;
    if (t > 6) {
        fallback("evfl: event type");
        goto fail;
    }
    if (put(r, K_TYPE, Py_NewRef(K[E_ACTION + t])) < 0) goto fail;
    unsigned cnt;
    uint64_t q;
    switch (t) {
    case 0:
        if (put(r, K_NEXT, ev_u16o(e, ev + 0x0A)) < 0 || put(r, K_ACTOR, ev_u16o(e, ev + 0x0C)) < 0 ||
            put(r, K_ACTION, ev_u16o(e, ev + 0x0E)) < 0 || put(r, K_PARAMS, ev_container_at(e, ev + 0x10)) < 0)
            goto fail;
        break;
    case 1:
        if (ev_u16(e, ev + 0x0A, &cnt) < 0) goto fail;
        if (put(r, K_ACTOR, ev_u16o(e, ev + 0x0C)) < 0 || put(r, K_QUERY, ev_u16o(e, ev + 0x0E)) < 0 ||
            put(r, K_PARAMS, ev_container_at(e, ev + 0x10)) < 0)
            goto fail;
        if (ev_ptr(e, ev + 0x18, &q) < 0 || put(r, K_CASES, ev_list(e, ev_case, q, 8, cnt)) < 0) goto fail;
        break;
    case 2:
        if (ev_u16(e, ev + 0x0A, &cnt) < 0 || ev_ptr(e, ev + 0x10, &q) < 0) goto fail;
        if (put(r, K_JOIN, ev_u16o(e, ev + 0x0C)) < 0 || put(r, K_FORKS, ev_list(e, ev_u16o, q, 2, cnt)) < 0) goto fail;
        break;
    case 3:
        if (put(r, K_NEXT, ev_u16o(e, ev + 0x0A)) < 0) goto fail;
        break;
    case 4:
        if (put(r, K_NEXT, ev_u16o(e, ev + 0x0A)) < 0 || put(r, K_PARAMS, ev_container_at(e, ev + 0x10)) < 0 ||
            put(r, K_FLOWCHART, ev_sptr(e, ev + 0x18)) < 0 || put(r, K_ENTRY_POINT, ev_sptr(e, ev + 0x20)) < 0)
            goto fail;
        break;
    case 5:
        if (ev_u16(e, ev + 0x0A, &cnt) < 0) goto fail;
        if (put(r, K_PARAMS, ev_container_at(e, ev + 0x10)) < 0) goto fail;
        if (ev_ptr(e, ev + 0x18, &q) < 0 || put(r, K_CASES, ev_list(e, ev_case, q, 8, cnt)) < 0) goto fail;
        if (put(r, K_FLOWCHART, ev_sptr(e, ev + 0x20)) < 0 || put(r, K_ENTRY_POINT, ev_sptr(e, ev + 0x28)) < 0)
            goto fail;
        break;
    case 6:
        if (put(r, K_NEXT, ev_u16o(e, ev + 0x0A)) < 0 || put(r, K_HASH, ev_u32o(e, ev + 0x0C)) < 0) goto fail;
        break;
    }
    return r;
fail:
    Py_DECREF(r);
    return NULL;
}

static PyObject *ev_flowchart(Ev *e, uint64_t p)
{
    if (ev_magic(e, p, "EVFL") < 0) return NULL;
    unsigned n_actors, n_events, n_entries, unused;
    if (ev_u16(e, p + 0x10, &n_actors) < 0 || ev_u16(e, p + 0x12, &unused) < 0 || ev_u16(e, p + 0x14, &unused) < 0 ||
        ev_u16(e, p + 0x16, &n_events) < 0 || ev_u16(e, p + 0x18, &n_entries) < 0)
        return NULL;
    PyObject *fc = PyDict_New(), *actors = NULL, *events = NULL, *eps = NULL, *ep_names = NULL;
    if (!fc) return NULL;
    if (put(fc, K_AT, u64o(p)) < 0 || put(fc, K_NAME, ev_sptr(e, p + 0x20)) < 0) goto fail;
    actors = PyList_New(0);
    events = PyList_New(0);
    eps = PyDict_New();
    if (!actors || !events || !eps) goto fail;
    if (PyDict_SetItem(fc, K[K_ACTORS], actors) < 0 || PyDict_SetItem(fc, K[K_EVENTS], events) < 0 ||
        PyDict_SetItem(fc, K[K_ENTRY_POINTS], eps) < 0)
        goto fail;
    uint64_t actors_p, events_p, names_p, entries_p;
    if (ev_ptr(e, p + 0x28, &actors_p) < 0 || ev_ptr(e, p + 0x30, &events_p) < 0) goto fail;
    if (ev_ptr(e, p + 0x38, &names_p) < 0 || !(ep_names = ev_dict_at(e, names_p))) goto fail;
    if (ev_ptr(e, p + 0x40, &entries_p) < 0) goto fail;
    for (unsigned i = 0; i < n_actors; i++) {
        PyObject *a = ev_actor(e, actors_p + 0x38 * (uint64_t)i);
        if (!a) goto fail;
        int r = PyList_Append(actors, a);
        Py_DECREF(a);
        if (r < 0) goto fail;
    }
    for (unsigned i = 0; i < n_events; i++) {
        PyObject *ev = ev_event(e, events_p + 0x30 * (uint64_t)i, i);
        if (!ev) goto fail;
        int r = PyList_Append(events, ev);
        Py_DECREF(ev);
        if (r < 0) goto fail;
    }
    for (unsigned i = 0; i < n_entries; i++) {
        uint64_t en = entries_p + 0x20 * (uint64_t)i, sp, vn, vp;
        unsigned nsub, nvar, main;
        if (ev_u16(e, en + 0x18, &nsub) < 0 || ev_u16(e, en + 0x1A, &nvar) < 0 || ev_u16(e, en + 0x1C, &main) < 0)
            goto fail;
        if (ev_ptr(e, en, &sp) < 0 || ev_ptr(e, en + 8, &vn) < 0) goto fail;
        PyObject *var_names = ev_dict_at(e, vn);
        if (!var_names) goto fail;
        PyObject *vars = PyDict_New();
        if (!vars || ev_ptr(e, en + 0x10, &vp) < 0) {
            Py_DECREF(var_names);
            Py_XDECREF(vars);
            goto fail;
        }
        for (unsigned k = 0; k < nvar; k++) {
            PyObject *vd = ev_vardef(e, vp + 0x10 * (uint64_t)k);
            int r = -1;
            if (vd && (Py_ssize_t)k < PyList_GET_SIZE(var_names))
                r = PyDict_SetItem(vars, PyList_GET_ITEM(var_names, k), vd);
            else if (vd)
                fallback("evfl: fewer variable names than variables");
            Py_XDECREF(vd);
            if (r < 0) {
                Py_DECREF(var_names);
                Py_DECREF(vars);
                goto fail;
            }
        }
        Py_DECREF(var_names);
        PyObject *ent = PyDict_New();
        if (!ent || put(ent, K_AT, u64o(en)) < 0 || put(ent, K_MAIN, PyLong_FromLong(main)) < 0 ||
            put(ent, K_SUB_FLOW_EVENTS, ev_list(e, ev_u16o, sp, 2, nsub)) < 0 || put(ent, K_VARIABLES, vars) < 0) {
            Py_XDECREF(ent);
            goto fail;
        }
        if ((Py_ssize_t)i >= PyList_GET_SIZE(ep_names)) {
            Py_DECREF(ent);
            fallback("evfl: fewer entry point names than entry points");
            goto fail;
        }
        int r = PyDict_SetItem(eps, PyList_GET_ITEM(ep_names, i), ent);
        Py_DECREF(ent);
        if (r < 0) goto fail;
    }
    Py_DECREF(actors);
    Py_DECREF(events);
    Py_DECREF(eps);
    Py_DECREF(ep_names);
    return fc;
fail:
    Py_DECREF(fc);
    Py_XDECREF(actors);
    Py_XDECREF(events);
    Py_XDECREF(eps);
    Py_XDECREF(ep_names);
    return NULL;
}

static PyObject *ev_clip(Ev *e, uint64_t c)
{
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (put(r, K_AT, u64o(c)) < 0 || put(r, K_START, ev_f32o(e, c)) < 0 || put(r, K_DURATION, ev_f32o(e, c + 4)) < 0 ||
        put(r, K_ACTOR, ev_u16o(e, c + 8)) < 0 || put(r, K_ACTION, ev_u16o(e, c + 0x0A)) < 0 ||
        put(r, K_PARAMS, ev_container_at(e, c + 0x10)) < 0) {
        Py_DECREF(r);
        return NULL;
    }
    return r;
}

static PyObject *ev_oneshot(Ev *e, uint64_t c)
{
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (put(r, K_AT, u64o(c)) < 0 || put(r, K_TIME, ev_f32o(e, c)) < 0 || put(r, K_ACTOR, ev_u16o(e, c + 4)) < 0 ||
        put(r, K_ACTION, ev_u16o(e, c + 6)) < 0 || put(r, K_PARAMS, ev_container_at(e, c + 0x10)) < 0) {
        Py_DECREF(r);
        return NULL;
    }
    return r;
}

static PyObject *ev_cut(Ev *e, uint64_t c)
{
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (put(r, K_AT, u64o(c)) < 0 || put(r, K_START, ev_f32o(e, c)) < 0 || put(r, K_NAME, ev_sptr(e, c + 8)) < 0 ||
        put(r, K_PARAMS, ev_container_at(e, c + 0x10)) < 0) {
        Py_DECREF(r);
        return NULL;
    }
    return r;
}

static PyObject *ev_timeline(Ev *e, uint64_t p)
{
    if (ev_magic(e, p, "TLIN") < 0) return NULL;
    unsigned n[6];
    for (int i = 0; i < 6; i++)
        if (ev_u16(e, p + 0x14 + 2 * i, &n[i]) < 0) return NULL;
    PyObject *tl = PyDict_New();
    if (!tl) return NULL;
    PyObject *lists[5] = {NULL, NULL, NULL, NULL, NULL};
    if (put(tl, K_AT, u64o(p)) < 0 || put(tl, K_NAME, ev_sptr(e, p + 0x20)) < 0 ||
        put(tl, K_DURATION, ev_f32o(e, p + 0x10)) < 0)
        goto fail;
    static const int lk[5] = {K_ACTORS, K_CLIPS, K_ONESHOTS, K_SUBTIMELINES, K_CUTS};
    for (int i = 0; i < 5; i++)
        if (!(lists[i] = PyList_New(0)) || PyDict_SetItem(tl, K[lk[i]], lists[i]) < 0) goto fail;
    uint64_t actors_p, clips_p, one_p, trig_p, sub_p, cuts_p;
    if (ev_ptr(e, p + 0x28, &actors_p) < 0 || ev_ptr(e, p + 0x30, &clips_p) < 0 || ev_ptr(e, p + 0x38, &one_p) < 0 ||
        ev_ptr(e, p + 0x40, &trig_p) < 0 || ev_ptr(e, p + 0x48, &sub_p) < 0 || ev_ptr(e, p + 0x50, &cuts_p) < 0)
        goto fail;
    if (put(tl, K_PARAMS, ev_container_at(e, p + 0x58)) < 0) goto fail;
    struct { PyObject *(*f)(Ev *, uint64_t); uint64_t base, step; unsigned n; } parts[5] = {
        {ev_actor, actors_p, 0x38, n[0]}, {ev_clip, clips_p, 0x18, n[2]}, {ev_oneshot, one_p, 0x18, n[3]},
        {ev_sptr, sub_p, 8, n[4]}, {ev_cut, cuts_p, 0x18, n[5]}};
    for (int k = 0; k < 5; k++)
        for (unsigned i = 0; i < parts[k].n; i++) {
            PyObject *x = parts[k].f(e, parts[k].base + parts[k].step * (uint64_t)i);
            if (!x) goto fail;
            int r = PyList_Append(lists[k], x);
            Py_DECREF(x);
            if (r < 0) goto fail;
        }
    for (int i = 0; i < 5; i++) Py_DECREF(lists[i]);
    return tl;
fail:
    for (int i = 0; i < 5; i++) Py_XDECREF(lists[i]);
    Py_DECREF(tl);
    return NULL;
}

/* evfl_parse(data) -> (ptr_slots, str_slots, version, reloc_off, file_size, flowcharts, timelines) */
static PyObject *evfl_parse(PyObject *self, PyObject *arg)
{
    if (!PyBytes_Check(arg)) {
        fallback("evfl: not bytes");
        return NULL;
    }
    if (ev_keys() < 0) return NULL;
    Ev e = {(const unsigned char *)PyBytes_AS_STRING(arg), (uint64_t)PyBytes_GET_SIZE(arg), NULL, NULL, 0};
    PyObject *res = NULL, *fcs = NULL, *tls = NULL;
    int gc_was = PyGC_Disable();
    e.ptr_slots = PySet_New(NULL);
    e.str_slots = PyDict_New();
    fcs = PyList_New(0);
    tls = PyList_New(0);
    if (!e.ptr_slots || !e.str_slots || !fcs || !tls) goto done;
    if (e.n < 8 || memcmp(e.d, "BFEVFL\0\0", 8) != 0) {
        fallback("evfl: bad magic");
        goto done;
    }
    uint32_t reloc_off, file_size;
    unsigned n_fc, n_tl;
    if (ev_u32(&e, 0x18, &reloc_off) < 0 || ev_u32(&e, 0x1C, &file_size) < 0 || ev_u16(&e, 0x20, &n_fc) < 0 ||
        ev_u16(&e, 0x22, &n_tl) < 0)
        goto done;
    uint64_t fc_arr, tl_arr, q;
    PyObject *names;
    if (ev_ptr(&e, 0x28, &fc_arr) < 0 || ev_ptr(&e, 0x30, &q) < 0 || !(names = ev_dict_at(&e, q))) goto done;
    Py_DECREF(names);
    if (ev_ptr(&e, 0x38, &tl_arr) < 0 || ev_ptr(&e, 0x40, &q) < 0 || !(names = ev_dict_at(&e, q))) goto done;
    Py_DECREF(names);
    for (unsigned i = 0; i < n_fc; i++) {
        if (ev_ptr(&e, fc_arr + 8 * (uint64_t)i, &q) < 0) goto done;
        PyObject *fc = ev_flowchart(&e, q);
        if (!fc) goto done;
        int r = PyList_Append(fcs, fc);
        Py_DECREF(fc);
        if (r < 0) goto done;
    }
    for (unsigned i = 0; i < n_tl; i++) {
        if (ev_ptr(&e, tl_arr + 8 * (uint64_t)i, &q) < 0) goto done;
        PyObject *tl = ev_timeline(&e, q);
        if (!tl) goto done;
        int r = PyList_Append(tls, tl);
        Py_DECREF(tl);
        if (r < 0) goto done;
    }
    res = Py_BuildValue("(OOy#kkOO)", e.ptr_slots, e.str_slots, (const char *)e.d + 8,
                        (Py_ssize_t)(e.n < 12 ? e.n - 8 : 4), (unsigned long)reloc_off, (unsigned long)file_size,
                        fcs, tls);
done:
    /* anything but running out of memory: the Python reader reads it (or fails) its own way */
    if (!res && PyErr_Occurred() && !PyErr_ExceptionMatches(Fallback) && !PyErr_ExceptionMatches(PyExc_MemoryError)) {
        PyErr_Clear();
        fallback("evfl: error");
    }
    Py_XDECREF(e.ptr_slots);
    Py_XDECREF(e.str_slots);
    Py_XDECREF(fcs);
    Py_XDECREF(tls);
    if (gc_was) PyGC_Enable();
    return res;
}

/* AINB read: ainb.Ainb._parse (with _read_blackboard and _check_tables_in_order), step for step. Every check that raises
   AinbError there, and every read past the end, steps aside here (Fallback) so the Python reader raises it. */

typedef struct {
    const unsigned char *d;
    int64_t n;
    const unsigned char *pool;  /* d[o_str:] */
    int64_t pool_n;
} Ab;

static const char *const PTYPES_TEXT[6] = {"int", "bool", "float", "string", "vec3", "ptr"};
static const char *const BBTYPES_TEXT[7] = {"string", "int", "u32", "float", "bool", "vec3", "ptr"};
enum { P_INT, P_BOOL, P_FLOAT, P_STRING, P_VEC3, P_PTR };
static PyObject *PT[6], *BT[7];  /* interned type names */

enum {
    A_NAME, A_FLAGS, A_VALUE, A_CLASS, A_NODE, A_PLUG, A_FLAG, A_NOTES, A_FILE, A_DEFAULT, A_PATH, A_HASHES, A_GUID,
    A_MAIN, A_SECONDARY, A_TYPE, A_INDEX, A_FLAGS2, A_HASH, A_UNK10, A_EXB_COUNT, A_EXB_SIZE, A_MULTI_COUNT, A_PAD1E,
    A_ATTACHMENTS, A_N_ATT, A_ATT_BASE, A_QUERY_BASE, A_QUERY_COUNT, A_X28, A_PROPERTIES, A_PROP_RANGES, A_INPUTS,
    A_OUTPUTS, A_IO_RANGES, A_PLUG_ENTRIES, A_PLUGS, A_PLUG_BASES, A_TRANSITION, A_EXTRA, A_DEBUG, A_COMMAND,
    A_CATEGORY, A_COUNT, A_SLOT, A_ACTION, A_REPLACED, A_PAD, A_ATTACHMENT, A_ENTRIES, A_PROP_ODD, A_IN_ODD,
    A_OUT_ODD, A_ATT_ODD, A_PLUG_ODD,
    NA
};

static const char *const A_TEXT[NA] = {
    "name", "flags", "value", "class", "node", "plug", "flag", "notes", "file", "default", "path", "hashes", "guid",
    "main", "secondary", "type", "index", "flags2", "hash", "unk10", "exb_count", "exb_size", "multi_count", "pad1e",
    "attachments", "_n_att", "_att_base", "query_base", "query_count", "x28", "properties", "_prop_ranges", "inputs",
    "outputs", "_io_ranges", "_plug_entries", "plugs", "_plug_bases", "transition", "extra", "debug", "command",
    "category", "count", "slot", "action", "replaced", "pad", "attachment", "entries", "_prop_odd", "_in_odd",
    "_out_odd", "_att_odd", "_plug_odd",
};

static PyObject *AK[NA];

static int ab_keys(void)
{
    for (int i = 0; i < NA; i++)
        if (!AK[i] && !(AK[i] = PyUnicode_InternFromString(A_TEXT[i]))) return -1;
    for (int i = 0; i < 6; i++)
        if (!PT[i] && !(PT[i] = PyUnicode_InternFromString(PTYPES_TEXT[i]))) return -1;
    for (int i = 0; i < 7; i++)
        if (!BT[i] && !(BT[i] = PyUnicode_InternFromString(BBTYPES_TEXT[i]))) return -1;
    return 0;
}

#define AB_FAIL(why) do { fallback("ainb: " why); goto fail; } while (0)

static int ab_in(Ab *a, int64_t o, int64_t size)
{
    if (o < 0 || o > a->n || size > a->n - o) return fallback("ainb: read out of range");
    return 0;
}

static int ab_u32(Ab *a, int64_t o, uint32_t *v)
{
    if (ab_in(a, o, 4) < 0) return -1;
    const unsigned char *p = a->d + o;
    *v = (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
    return 0;
}

static int ab_u16(Ab *a, int64_t o, unsigned *v)
{
    if (ab_in(a, o, 2) < 0) return -1;
    *v = a->d[o] | (unsigned)a->d[o + 1] << 8;
    return 0;
}

static int64_t fdiv(int64_t x, int64_t y) { int64_t q = x / y; return (x % y && (x < 0) != (y < 0)) ? q - 1 : q; }
static int64_t fmod_(int64_t x, int64_t y) { int64_t r = x % y; return (r && (r < 0) != (y < 0)) ? r + y : r; }

/* pool.get(off): the pool's bytes from off to the next NUL, as UTF-8 */
static PyObject *ab_str(Ab *a, int64_t off)
{
    if (off < 0 || off >= a->pool_n) {
        fallback("ainb: string offset");
        return NULL;
    }
    const unsigned char *e = memchr(a->pool + off, 0, (size_t)(a->pool_n - off));
    if (!e) {
        fallback("ainb: string not ended");
        return NULL;
    }
    return PyUnicode_DecodeUTF8((const char *)a->pool + off, e - (a->pool + off), NULL);
}

static PyObject *ab_str_at(Ab *a, int64_t o)  /* pool.get(r.u32(o)) */
{
    uint32_t v;
    return ab_u32(a, o, &v) < 0 ? NULL : ab_str(a, v);
}

static PyObject *ab_u32o(Ab *a, int64_t o)
{
    uint32_t v;
    return ab_u32(a, o, &v) < 0 ? NULL : PyLong_FromUnsignedLong(v);
}

static PyObject *ab_i32o(Ab *a, int64_t o)
{
    uint32_t v;
    return ab_u32(a, o, &v) < 0 ? NULL : PyLong_FromLong((int32_t)v);
}

static PyObject *ab_i16o(Ab *a, int64_t o)
{
    unsigned v;
    return ab_u16(a, o, &v) < 0 ? NULL : PyLong_FromLong((int16_t)v);
}

static PyObject *ab_f32o(Ab *a, int64_t o)
{
    if (ab_in(a, o, 4) < 0) return NULL;
    double x = PyFloat_Unpack4((const char *)a->d + o, 1);
    if (x == -1.0 && PyErr_Occurred()) return NULL;
    return PyFloat_FromDouble(x);
}

static int aput(PyObject *d, int key, PyObject *v)
{
    if (!v) return -1;
    int r = PyDict_SetItem(d, AK[key], v);
    Py_DECREF(v);
    return r;
}

/* _read_value(t, o) for int, bool, float, string, vec3 */
static PyObject *ab_value(Ab *a, int t, int64_t o)
{
    switch (t) {
    case P_INT: return ab_i32o(a, o);
    case P_BOOL: {
        uint32_t v;
        if (ab_u32(a, o, &v) < 0) return NULL;
        if (v <= 1) return PyBool_FromLong(v);
        return PyLong_FromUnsignedLong(v);
    }
    case P_FLOAT: return ab_f32o(a, o);
    case P_STRING: return ab_str_at(a, o);
    case P_VEC3: {
        PyObject *l = PyList_New(3);
        if (!l) return NULL;
        for (int i = 0; i < 3; i++) {
            PyObject *x = ab_f32o(a, o + 4 * i);
            if (!x) {
                Py_DECREF(l);
                return NULL;
            }
            PyList_SET_ITEM(l, i, x);
        }
        return l;
    }
    }
    fallback("ainb: value type");
    return NULL;
}

static PyObject *ab_prop(Ab *a, int t, int64_t o)
{
    uint32_t name, flags;
    if (ab_u32(a, o, &name) < 0 || ab_u32(a, o + 4, &flags) < 0) return NULL;
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (t == P_PTR) {
        if (aput(r, A_NAME, ab_str(a, name)) < 0 || aput(r, A_CLASS, ab_str(a, flags)) < 0 ||
            aput(r, A_FLAGS, ab_u32o(a, o + 8)) < 0) goto fail;
    } else {
        if (aput(r, A_NAME, ab_str(a, name)) < 0 || aput(r, A_FLAGS, PyLong_FromUnsignedLong(flags)) < 0 ||
            aput(r, A_VALUE, ab_value(a, t, o + 8)) < 0) goto fail;
    }
    return r;
fail:
    Py_DECREF(r);
    return NULL;
}

static PyObject *ab_input(Ab *a, int t, int64_t o)
{
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (t == P_PTR) {
        if (aput(r, A_NAME, ab_str_at(a, o)) < 0 || aput(r, A_CLASS, ab_str_at(a, o + 4)) < 0 ||
            aput(r, A_NODE, ab_i16o(a, o + 8)) < 0 || aput(r, A_PLUG, ab_i16o(a, o + 10)) < 0 ||
            aput(r, A_FLAGS, ab_u32o(a, o + 12)) < 0 || aput(r, A_VALUE, ab_u32o(a, o + 16)) < 0) goto fail;
    } else {
        if (aput(r, A_NAME, ab_str_at(a, o)) < 0 || aput(r, A_NODE, ab_i16o(a, o + 4)) < 0 ||
            aput(r, A_PLUG, ab_i16o(a, o + 6)) < 0 || aput(r, A_FLAGS, ab_u32o(a, o + 8)) < 0 ||
            aput(r, A_VALUE, ab_value(a, t, o + 12)) < 0) goto fail;
    }
    return r;
fail:
    Py_DECREF(r);
    return NULL;
}

static PyObject *ab_output(Ab *a, int t, int64_t o)
{
    uint32_t w;
    if (ab_u32(a, o, &w) < 0) return NULL;
    PyObject *r = PyDict_New();
    if (!r) return NULL;
    if (aput(r, A_NAME, ab_str(a, w & 0x7FFFFFFF)) < 0 || aput(r, A_FLAG, PyLong_FromLong(w >> 31)) < 0) goto fail;
    if (t == P_PTR && aput(r, A_CLASS, ab_str_at(a, o + 4)) < 0) goto fail;
    return r;
fail:
    Py_DECREF(r);
    return NULL;
}

/* list(src[lo:lo + cnt]), sliced the way Python slices (cut at the end) */
static PyObject *ab_slice(PyObject *src, uint64_t lo, uint64_t cnt)
{
    Py_ssize_t n = PyList_GET_SIZE(src);
    uint64_t hi = lo + cnt;
    if (lo > (uint64_t)n) lo = n;
    if (hi > (uint64_t)n) hi = n;
    if (hi < lo) hi = lo;
    return PyList_GetSlice(src, (Py_ssize_t)lo, (Py_ssize_t)hi);
}

/* d[lo:hi] as Python slices bytes */
static PyObject *ab_bytes(Ab *a, int64_t lo, int64_t hi)
{
    if (lo < 0 || hi < 0) {
        fallback("ainb: negative slice");
        return NULL;
    }
    if (lo > a->n) lo = a->n;
    if (hi > a->n) hi = a->n;
    if (hi < lo) hi = lo;
    return PyBytes_FromStringAndSize((const char *)a->d + lo, (Py_ssize_t)(hi - lo));
}

static PyObject *tuple_u(int n, const int64_t *v)
{
    PyObject *t = PyTuple_New(n);
    if (!t) return NULL;
    for (int i = 0; i < n; i++) {
        PyObject *x = PyLong_FromLongLong(v[i]);
        if (!x) {
            Py_DECREF(t);
            return NULL;
        }
        PyTuple_SET_ITEM(t, i, x);
    }
    return t;
}

/* struct.unpack_from(fmt, d, o) for formats of B/H/h/I/i letters, as a tuple */
static PyObject *ab_unpack(Ab *a, const char *fmt, int64_t o)
{
    int64_t v[16];
    int n = 0;
    for (const char *f = fmt; *f; f++) {
        unsigned u16;
        uint32_t u32;
        switch (*f) {
        case 'B':
            if (ab_in(a, o, 1) < 0) return NULL;
            v[n++] = a->d[o];
            o += 1;
            break;
        case 'H': case 'h':
            if (ab_u16(a, o, &u16) < 0) return NULL;
            v[n++] = *f == 'h' ? (int16_t)u16 : (int64_t)u16;
            o += 2;
            break;
        case 'I': case 'i':
            if (ab_u32(a, o, &u32) < 0) return NULL;
            v[n++] = *f == 'i' ? (int32_t)u32 : (int64_t)u32;
            o += 4;
            break;
        }
    }
    return tuple_u(n, v);
}

static int list_add(PyObject *l, PyObject *x)
{
    if (!x) return -1;
    int r = PyList_Append(l, x);
    Py_DECREF(x);
    return r;
}

/* _read_blackboard: (bb, bb_files, _bb_end) */
static int ab_blackboard(Ab *a, int64_t o, PyObject **bb_out, PyObject **files_out, int64_t *end_out)
{
    static const int vsize[7] = {4, 4, 4, 4, 4, 12, 0};
    static const int as_ptype[7] = {P_STRING, P_INT, -1, P_FLOAT, P_BOOL, P_VEC3, P_PTR};
    unsigned hdr[7][4];
    for (int i = 0; i < 7; i++)
        for (int j = 0; j < 4; j++)
            if (ab_u16(a, o + 8 * i + 2 * j, &hdr[i][j]) < 0) return -1;
    PyObject *bb = PyDict_New(), *files = NULL;
    PyObject *lists[7] = {0};
    if (!bb) return -1;
    for (int i = 0; i < 7; i++) {
        lists[i] = PyList_New(0);
        if (!lists[i] || PyDict_SetItem(bb, BT[i], lists[i]) < 0) goto fail;
    }
    int64_t p = o + 0x38;
    int refs_needed = -1;
    for (int i = 0; i < 7; i++) {
        if (hdr[i][3]) AB_FAIL("blackboard header padding is set");
        for (unsigned c = 0; c < hdr[i][0]; c++) {
            uint32_t w, notes;
            if (ab_u32(a, p, &w) < 0 || ab_u32(a, p + 4, &notes) < 0) goto fail;
            PyObject *e = PyDict_New();
            if (!e) goto fail;
            if (aput(e, A_NAME, ab_str(a, w & 0x3FFFFF)) < 0 || aput(e, A_FLAGS, PyLong_FromLong((w >> 22) & 3)) < 0 ||
                aput(e, A_NOTES, ab_str(a, notes)) < 0) {
                Py_DECREF(e);
                goto fail;
            }
            if (w >> 31) {
                int f = (w >> 24) & 0x7F;
                if (aput(e, A_FILE, PyLong_FromLong(f)) < 0) {
                    Py_DECREF(e);
                    goto fail;
                }
                if (f > refs_needed) refs_needed = f;
            } else if ((w >> 24) & 0x7F) {
                Py_DECREF(e);
                AB_FAIL("blackboard file index without its valid bit");
            }
            if (list_add(lists[i], e) < 0) goto fail;
            p += 8;
        }
    }
    int64_t vbase = p, vlen = 0;
    for (int i = 0; i < 7; i++) {
        Py_ssize_t cnt = PyList_GET_SIZE(lists[i]);
        for (Py_ssize_t k = 0; k < cnt; k++) {
            int64_t vo = vbase + hdr[i][2] + k * vsize[i];
            PyObject *v;
            if (i == 6) v = Py_NewRef(Py_None);
            else if (i == 2) v = ab_u32o(a, vo);
            else v = ab_value(a, as_ptype[i], vo);
            if (aput(PyList_GET_ITEM(lists[i], k), A_DEFAULT, v) < 0) goto fail;
        }
        vlen += cnt * vsize[i];
    }
    if (hdr[6][2] != vlen) AB_FAIL("blackboard value layout");
    files = PyList_New(0);
    if (!files) goto fail;
    int64_t q = vbase + vlen;
    for (int k = 0; k <= refs_needed; k++) {
        uint32_t f[4];
        for (int j = 0; j < 4; j++)
            if (ab_u32(a, q + 4 * j, &f[j]) < 0) goto fail;
        PyObject *e = PyDict_New();
        if (!e) goto fail;
        int64_t hs[3] = {f[1], f[2], f[3]};
        if (aput(e, A_PATH, ab_str(a, f[0])) < 0 || aput(e, A_HASHES, tuple_u(3, hs)) < 0) {
            Py_DECREF(e);
            goto fail;
        }
        if (list_add(files, e) < 0) goto fail;
        q += 16;
    }
    for (int i = 0; i < 7; i++) Py_DECREF(lists[i]);
    *bb_out = bb;
    *files_out = files;
    *end_out = q;
    return 0;
fail:
    for (int i = 0; i < 7; i++) Py_XDECREF(lists[i]);
    Py_DECREF(bb);
    Py_XDECREF(files);
    return -1;
}

/* dict d's key k, or a new {} stored there (setdefault(k, {})) */
static PyObject *setdefault_dict(PyObject *d, int k)
{
    PyObject *v = PyDict_GetItemWithError(d, AK[k]);
    if (v) return v;
    if (PyErr_Occurred()) return NULL;
    v = PyDict_New();
    if (!v) return NULL;
    int r = PyDict_SetItem(d, AK[k], v);
    Py_DECREF(v);
    return r < 0 ? NULL : v;
}

static int set_odd(PyObject *owner, int k, PyObject *key, int64_t base)
{
    PyObject *d = setdefault_dict(owner, k);
    if (!d) return -1;
    PyObject *b = PyLong_FromLongLong(base);
    if (!b) return -1;
    int r = PyDict_SetItem(d, key, b);
    Py_DECREF(b);
    return r;
}

/* What _parse keeps per node and attachment on the side (the model's _prop_ranges, _io_ranges, _att_base, _n_att,
   _plug_entries: the Python reader deletes them all again in _check_tables_in_order, and a key that comes and goes
   leaves the order of the others as it was, so here they never go in the dicts) */
typedef struct {
    uint32_t param, att_base, n_att;
    uint32_t prop[6][2];
    uint32_t io[6][4];
    unsigned plug[10][2];
} NodeR;

/* one node's parameter region at pa (up to end): properties, inputs, outputs, plugs */
static int ab_node_params(Ab *a, PyObject *n, NodeR *r, int64_t pa, int64_t end, PyObject **props, PyObject **inputs,
                          PyObject **outputs, int64_t *expect)
{
    PyObject *pd = PyDict_New();
    if (!pd || PyDict_SetItem(n, AK[A_PROPERTIES], pd) < 0) goto fail0;
    for (int t = 0; t < 6; t++) {
        if (ab_u32(a, pa + 8 * t, &r->prop[t][0]) < 0 || ab_u32(a, pa + 8 * t + 4, &r->prop[t][1]) < 0) goto fail0;
        PyObject *sl = ab_slice(props[t], r->prop[t][0], r->prop[t][1]);
        int bad = !sl || PyDict_SetItem(pd, PT[t], sl) < 0;
        Py_XDECREF(sl);
        if (bad) goto fail0;
    }
    Py_CLEAR(pd);
    PyObject *ind = PyDict_New(), *outd = PyDict_New();
    int bad = !ind || !outd || PyDict_SetItem(n, AK[A_INPUTS], ind) < 0 || PyDict_SetItem(n, AK[A_OUTPUTS], outd) < 0;
    for (int t = 0; t < 6 && !bad; t++) {
        for (int j = 0; j < 4 && !bad; j++)
            if (ab_u32(a, pa + 0x30 + 16 * t + 4 * j, &r->io[t][j]) < 0) bad = 1;
        if (bad) break;
        PyObject *si = ab_slice(inputs[t], r->io[t][0], r->io[t][1]), *so = ab_slice(outputs[t], r->io[t][2], r->io[t][3]);
        if (!si || !so || PyDict_SetItem(ind, PT[t], si) < 0 || PyDict_SetItem(outd, PT[t], so) < 0) bad = 1;
        Py_XDECREF(si);
        Py_XDECREF(so);
    }
    Py_XDECREF(ind);
    Py_XDECREF(outd);
    if (bad || ab_in(a, pa + 0x90, 20) < 0) return -1;
    const unsigned char *pe = a->d + pa + 0x90;
    unsigned total = 0;
    for (int k = 0; k < 10; k++) {
        r->plug[k][0] = pe[2 * k];
        r->plug[k][1] = pe[2 * k + 1];
        total += pe[2 * k];
    }
    uint32_t ptrs[10 * 255];
    for (unsigned k = 0; k < total; k++)
        if (ab_u32(a, pa + 0xA4 + 4 * (int64_t)k, &ptrs[k]) < 0) return -1;
    int64_t data_start = pa + 0xA4 + 4 * (int64_t)total;
    if (total && ptrs[0] != data_start) return fallback("ainb: plug data not right after its pointers");
    PyObject *plugs = PyList_New(10), *flat = PyList_New(0);
    bad = !plugs || !flat;
    for (int k = 0; k < 10 && !bad; k++) {
        PyObject *e = PyList_New(0);
        if (!e) bad = 1;
        else PyList_SET_ITEM(plugs, k, e);
    }
    if (!bad && PyDict_SetItem(n, AK[A_PLUGS], plugs) < 0) bad = 1;
    unsigned j = 0;
    for (int kind = 0; kind < 10 && !bad; kind++)
        for (unsigned c = 0; c < r->plug[kind][0] && !bad; c++, j++) {
            int64_t q = ptrs[j], nxt = j + 1 < total ? ptrs[j + 1] : end;
            if (nxt < q) {
                fallback("ainb: plug data out of order");
                bad = 1;
                break;
            }
            PyObject *pl = PyDict_New();
            if (!pl) {
                bad = 1;
            } else if (aput(pl, A_NODE, ab_i32o(a, q)) < 0 ||
                       (kind == 3 ? aput(pl, A_TRANSITION, ab_u32o(a, q + 4))
                                  : aput(pl, A_NAME, ab_str_at(a, q + 4))) < 0 ||
                       aput(pl, A_EXTRA, ab_bytes(a, q + 8, nxt)) < 0) {
                Py_DECREF(pl);
                bad = 1;
            } else if (list_add(flat, pl) < 0) {
                bad = 1;
            }
        }
    unsigned k0 = 0;
    for (int k = 0; k < 10 && !bad; k++) {
        unsigned cnt = r->plug[k][0], base = r->plug[k][1];
        if (base != k0 && cnt) {
            fallback("ainb: plug kind base");
            bad = 1;
            break;
        }
        PyObject *sl = ab_slice(flat, base, cnt);
        if (!sl || PyList_SetItem(plugs, k, sl) < 0) bad = 1;
        k0 += cnt;
    }
    Py_XDECREF(plugs);
    Py_XDECREF(flat);
    if (bad) return -1;
    if (!total) {
        if (data_start != end) return fallback("ainb: unread bytes after a node's parameters");
        *expect = data_start;
    } else {
        *expect = end;
    }
    return 0;
fail0:
    Py_XDECREF(pd);
    return -1;
}

/* ainb_parse(data) -> (version, nquery, nout, x54, x58, cat, pool_raw (a bytearray), pool_index, name, category, commands,
   multi, nodes, bb_files, bb_end, bb, attachments, transitions, queries, exb, modules, actions, bb_id, replacement,
   x6c, enums): Ainb._parse's attributes, in the order it sets them */
static PyObject *ainb_parse(PyObject *self, PyObject *arg)
{
    if (!PyBytes_Check(arg)) {
        fallback("ainb: not bytes");
        return NULL;
    }
    if (ab_keys() < 0) return NULL;
    Ab a = {(const unsigned char *)PyBytes_AS_STRING(arg), PyBytes_GET_SIZE(arg), NULL, 0};
    PyObject *res = NULL, *index = NULL, *name = NULL, *category = NULL, *commands = NULL, *props[6] = {0},
             *inputs[6] = {0}, *outputs[6] = {0}, *multi = NULL, *nodes = NULL, *bb = NULL, *bb_files = NULL,
             *att_index = NULL, *atts = NULL, *trans = NULL, *queries = NULL, *exb = NULL, *modules = NULL,
             *actions = NULL, *bb_id = NULL, *repl = NULL, *enums = NULL, *pool_bytes = NULL;
    NodeR *nr = NULL;
    uint32_t (*att_pr)[12] = NULL;
    int gc_was = PyGC_Disable();
    if (a.n < 0x74 || memcmp(a.d, "AIB ", 4) != 0) AB_FAIL("not an AINB file");
    uint32_t h[28];
    for (int i = 0; i < 28; i++) ab_u32(&a, 4 + 4 * i, &h[i]);
    uint32_t version = h[0], fname = h[1], ncmd = h[2], nnode = h[3], nquery = h[4], natt = h[5], nout = h[6],
             o_bb = h[7], o_str = h[8], o_enum = h[9], o_prop = h[10], o_trans = h[11], o_io = h[12],
             o_multi = h[13], o_att = h[14], o_attidx = h[15], o_exb = h[16], o_repl = h[17], o_query = h[18],
             o_x50 = h[19], x54 = h[20], x58 = h[21], o_module = h[22], catname = h[23], cat = h[24],
             o_action = h[25], o_x6c = h[26], o_bbid = h[27];
    if (version != 0x408) AB_FAIL("version");
    if (x54 || x58) AB_FAIL("header fields 0x54/0x58 are set");
    if (o_x50 != o_trans) AB_FAIL("header field 0x50 is not the transition offset");
    /* (counts the file can't hold: the Python reader fails reading them, and this one shouldn't allocate for them) */
    if ((int64_t)nnode * 0x3C > a.n || (int64_t)natt * 16 > a.n) AB_FAIL("table count past the end of the file");

    /* StringPool(d[o_str:]): NUL-ended UTF-8 strings to the end of the file; index: each one's first offset */
    {
        int64_t s0 = (int64_t)o_str < a.n ? (int64_t)o_str : a.n;
        a.pool = a.d + s0;
        a.pool_n = a.n - s0;
        if (!(index = PyDict_New())) goto fail;
        int64_t p = 0;
        while (p < a.pool_n) {
            const unsigned char *e = memchr(a.pool + p, 0, (size_t)(a.pool_n - p));
            if (!e) AB_FAIL("string pool not ended");
            PyObject *s = PyUnicode_DecodeUTF8((const char *)a.pool + p, e - (a.pool + p), NULL);
            if (!s) goto fail;
            PyObject *off = PyLong_FromLongLong(p);
            PyObject *got = off ? PyDict_SetDefault(index, s, off) : NULL;
            Py_DECREF(s);
            Py_XDECREF(off);
            if (!got) goto fail;
            p = (e - a.pool) + 1;
        }
        if (!(pool_bytes = PyByteArray_FromStringAndSize((const char *)a.pool, (Py_ssize_t)a.pool_n))) goto fail;
    }
    if (!(name = ab_str(&a, fname)) || !(category = ab_str(&a, catname))) goto fail;

    if (!(commands = PyList_New(0))) goto fail;
    int64_t p = 0x74;
    for (uint32_t i = 0; i < ncmd; i++, p += 0x18) {
        uint32_t nm;
        unsigned main_, sec;
        if (ab_u32(&a, p, &nm) < 0 || ab_in(&a, p + 4, 16) < 0 || ab_u16(&a, p + 20, &main_) < 0 ||
            ab_u16(&a, p + 22, &sec) < 0) goto fail;
        PyObject *c = PyDict_New();
        if (!c || aput(c, A_NAME, ab_str(&a, nm)) < 0 ||
            aput(c, A_GUID, PyBytes_FromStringAndSize((const char *)a.d + p + 4, 16)) < 0 ||
            aput(c, A_MAIN, PyLong_FromLong(main_)) < 0 || aput(c, A_SECONDARY, PyLong_FromLong(sec)) < 0) {
            Py_XDECREF(c);
            goto fail;
        }
        if (list_add(commands, c) < 0) goto fail;
    }

    /* the global tables: nodes and attachments hold ranges of them */
    {
        uint32_t offs[6], io[12];
        for (int i = 0; i < 6; i++)
            if (ab_u32(&a, o_prop + 4 * i, &offs[i]) < 0) goto fail;
        for (int t = 0; t < 6; t++) {
            int64_t lo = offs[t], hi = t < 5 ? offs[t + 1] : o_io, size = t == P_VEC3 ? 20 : 12;
            if (fmod_(hi - lo, size)) AB_FAIL("property table size");
            if (!(props[t] = PyList_New(0))) goto fail;
            for (int64_t i = 0; i < fdiv(hi - lo, size); i++)
                if (list_add(props[t], ab_prop(&a, t, lo + i * size)) < 0) goto fail;
        }
        for (int i = 0; i < 12; i++)
            if (ab_u32(&a, o_io + 4 * i, &io[i]) < 0) goto fail;
        for (int t = 0; t < 6; t++) {
            int64_t ia = io[2 * t], oa = io[2 * t + 1], ib = oa, ob = t < 5 ? io[2 * t + 2] : o_multi;
            int64_t isz = t == P_VEC3 ? 24 : t == P_PTR ? 20 : 16, osz = t == P_PTR ? 8 : 4;
            if (fmod_(ib - ia, isz) || fmod_(ob - oa, osz)) AB_FAIL("input/output table size");
            if (!(inputs[t] = PyList_New(0)) || !(outputs[t] = PyList_New(0))) goto fail;
            for (int64_t k = 0; k < fdiv(ib - ia, isz); k++)
                if (list_add(inputs[t], ab_input(&a, t, ia + k * isz)) < 0) goto fail;
            for (int64_t k = 0; k < fdiv(ob - oa, osz); k++)
                if (list_add(outputs[t], ab_output(&a, t, oa + k * osz)) < 0) goto fail;
        }
        int64_t multi_end = o_trans >= o_multi ? o_trans : o_query;
        if (!(multi = PyList_New(0))) goto fail;
        for (int64_t k = 0; k < fdiv(multi_end - (int64_t)o_multi, 8); k++)
            if (list_add(multi, ab_unpack(&a, "hhI", o_multi + 8 * k)) < 0) goto fail;
    }

    /* nodes */
    if (!(nodes = PyList_New(0))) goto fail;
    if (!(nr = PyMem_Calloc(nnode ? nnode : 1, sizeof(NodeR)))) {
        PyErr_NoMemory();
        goto fail;
    }
    for (uint32_t i = 0; i < nnode; i++, p += 0x3C) {
        if (ab_in(&a, p, 0x3C) < 0) goto fail;
        unsigned ntype, n_att, exb_n, exb_sz, multi_n, pad1e, q_base, q_n;
        uint32_t nm, nhash, unk10, x28;
        ab_u16(&a, p, &ntype);
        ab_u16(&a, p + 4, &n_att);
        ab_u32(&a, p + 8, &nm);
        ab_u32(&a, p + 12, &nhash);
        ab_u32(&a, p + 16, &unk10);
        ab_u32(&a, p + 20, &nr[i].param);
        ab_u16(&a, p + 24, &exb_n);
        ab_u16(&a, p + 26, &exb_sz);
        ab_u16(&a, p + 28, &multi_n);
        ab_u16(&a, p + 30, &pad1e);
        ab_u32(&a, p + 32, &nr[i].att_base);
        ab_u16(&a, p + 36, &q_base);
        ab_u16(&a, p + 38, &q_n);
        ab_u32(&a, p + 40, &x28);
        nr[i].n_att = n_att;
        PyObject *n = PyDict_New();
        if (!n || aput(n, A_TYPE, PyLong_FromLong(ntype)) < 0 || aput(n, A_INDEX, ab_i16o(&a, p + 2)) < 0 ||
            aput(n, A_FLAGS, PyLong_FromLong(a.d[p + 6])) < 0 || aput(n, A_FLAGS2, PyLong_FromLong(a.d[p + 7])) < 0 ||
            aput(n, A_NAME, ab_str(&a, nm)) < 0 || aput(n, A_HASH, PyLong_FromUnsignedLong(nhash)) < 0 ||
            aput(n, A_UNK10, PyLong_FromUnsignedLong(unk10)) < 0 || aput(n, A_EXB_COUNT, PyLong_FromLong(exb_n)) < 0 ||
            aput(n, A_EXB_SIZE, PyLong_FromLong(exb_sz)) < 0 || aput(n, A_MULTI_COUNT, PyLong_FromLong(multi_n)) < 0 ||
            aput(n, A_PAD1E, PyLong_FromLong(pad1e)) < 0 || aput(n, A_ATTACHMENTS, PyList_New(0)) < 0 ||
            aput(n, A_QUERY_BASE, PyLong_FromLong(q_base)) < 0 || aput(n, A_QUERY_COUNT, PyLong_FromLong(q_n)) < 0 ||
            aput(n, A_X28, PyLong_FromUnsignedLong(x28)) < 0 ||
            aput(n, A_GUID, PyBytes_FromStringAndSize((const char *)a.d + p + 44, 16)) < 0) {
            Py_XDECREF(n);
            goto fail;
        }
        if (list_add(nodes, n) < 0) goto fail;
    }
    int64_t node_end = p, bb_end, expect;

    if (ab_blackboard(&a, o_bb, &bb, &bb_files, &bb_end) < 0) goto fail;

    /* node parameter regions, in node order, each from where the last one ended */
    expect = bb_end;
    for (uint32_t i = 0; i < nnode; i++) {
        int64_t pa = nr[i].param, end = i + 1 < nnode ? nr[i + 1].param : o_attidx;
        if (pa != expect) AB_FAIL("node parameters not where expected");
        if (ab_node_params(&a, PyList_GET_ITEM(nodes, i), &nr[i], pa, end, props, inputs, outputs, &expect) < 0)
            goto fail;
    }
    if (o_attidx != expect) AB_FAIL("attachment index array not where expected");

    /* attachments */
    if (!(att_index = PyList_New(0)) || !(atts = PyList_New(0))) goto fail;
    for (int64_t k = 0; k < fdiv((int64_t)o_att - o_attidx, 4); k++)
        if (list_add(att_index, ab_u32o(&a, o_attidx + 4 * k)) < 0) goto fail;
    if (!(att_pr = PyMem_Calloc(natt ? natt : 1, sizeof *att_pr))) {
        PyErr_NoMemory();
        goto fail;
    }
    {
        int64_t q = o_att;
        uint32_t *par = att_pr ? PyMem_Calloc(natt ? natt : 1, sizeof(uint32_t)) : NULL;
        if (!par) {
            PyErr_NoMemory();
            goto fail;
        }
        int bad = 0;
        for (uint32_t k = 0; k < natt && !bad; k++, q += 16) {
            uint32_t nm, ahash;
            unsigned exb_n, exb_sz;
            if (ab_u32(&a, q, &nm) < 0 || ab_u32(&a, q + 4, &par[k]) < 0 || ab_u16(&a, q + 8, &exb_n) < 0 ||
                ab_u16(&a, q + 10, &exb_sz) < 0 || ab_u32(&a, q + 12, &ahash) < 0) {
                bad = 1;
                break;
            }
            PyObject *at = PyDict_New();
            if (!at || aput(at, A_NAME, ab_str(&a, nm)) < 0 || aput(at, A_EXB_COUNT, PyLong_FromLong(exb_n)) < 0 ||
                aput(at, A_EXB_SIZE, PyLong_FromLong(exb_sz)) < 0 ||
                aput(at, A_HASH, PyLong_FromUnsignedLong(ahash)) < 0) {
                Py_XDECREF(at);
                bad = 1;
                break;
            }
            if (list_add(atts, at) < 0) bad = 1;
        }
        for (uint32_t k = 0; k < natt && !bad; k++) {
            PyObject *at = PyList_GET_ITEM(atts, k);
            int64_t op = par[k];
            if (op != q + 0x64 * (int64_t)k) {
                fallback("ainb: attachment parameters not where expected");
                bad = 1;
                break;
            }
            if (aput(at, A_DEBUG, ab_u32o(&a, op)) < 0) {
                bad = 1;
                break;
            }
            for (int j = 0; j < 12 && !bad; j++)
                if (ab_u32(&a, op + 4 + 4 * j, &att_pr[k][j]) < 0) bad = 1;
            PyObject *pd = bad ? NULL : PyDict_New();
            if (!pd || PyDict_SetItem(at, AK[A_PROPERTIES], pd) < 0) bad = 1;
            for (int t = 0; t < 6 && !bad; t++) {
                PyObject *sl = ab_slice(props[t], att_pr[k][2 * t], att_pr[k][2 * t + 1]);
                if (!sl || PyDict_SetItem(pd, PT[t], sl) < 0) bad = 1;
                Py_XDECREF(sl);
            }
            Py_XDECREF(pd);
            uint32_t tail[12];
            for (int j = 0; j < 12 && !bad; j++)
                if (ab_u32(&a, op + 0x34 + 4 * j, &tail[j]) < 0) bad = 1;
            for (int j = 0; j < 6 && !bad; j++)
                if (tail[2 * j] || tail[2 * j + 1] != op + 0x64) {
                    fallback("ainb: unknown values after an attachment's properties");
                    bad = 1;
                }
        }
        PyMem_Free(par);
        if (bad) goto fail;
        if (q + 0x64 * (int64_t)natt != o_prop) AB_FAIL("attachment parameters don't end at the property table");
    }
    for (uint32_t i = 0; i < nnode; i++)  /* node -> attachment links through the attachment index array */
        if (aput(PyList_GET_ITEM(nodes, i), A_ATTACHMENTS, ab_slice(att_index, nr[i].att_base, nr[i].n_att)) < 0)
            goto fail;

    /* transitions */
    if (!(trans = PyList_New(0))) goto fail;
    if (o_trans < o_query) {
        uint32_t first;
        if (ab_u32(&a, o_trans, &first) < 0) goto fail;
        int64_t cnt = fdiv((int64_t)first - o_trans, 4), q = first;
        for (int64_t k = 0; k < cnt; k++) {  /* (the Python reader reads every offset first: they all have to be there) */
            uint32_t to;
            if (ab_u32(&a, o_trans + 4 * k, &to) < 0) goto fail;
        }
        for (int64_t k = 0; k < cnt; k++) {
            uint32_t to, flags;
            ab_u32(&a, o_trans + 4 * k, &to);
            if (to != q) AB_FAIL("transition entries out of order");
            if (ab_u32(&a, q, &flags) < 0) goto fail;
            PyObject *t = PyDict_New();
            if (!t || aput(t, A_FLAGS, PyLong_FromUnsignedLong(flags)) < 0 ||
                ((flags & 0xFF) == 0 && aput(t, A_COMMAND, ab_str_at(&a, q + 4)) < 0)) {
                Py_XDECREF(t);
                goto fail;
            }
            q += (flags & 0xFF) == 0 ? 8 : 4;
            if (list_add(trans, t) < 0) goto fail;
        }
        if (q != o_query) AB_FAIL("transition table doesn't end at the query table");
    }
    /* queries, then the expression binary */
    {
        int64_t q_end = o_exb ? o_exb : o_module;
        if (fmod_(q_end - o_query, 4)) AB_FAIL("query table size");
        if (!(queries = PyList_New(0))) goto fail;
        for (int64_t k = 0; k < fdiv(q_end - o_query, 4); k++)
            if (list_add(queries, ab_unpack(&a, "HH", o_query + 4 * k)) < 0) goto fail;
        if (o_exb) {
            if (!(exb = ab_bytes(&a, o_exb, o_module))) goto fail;
        } else {
            exb = Py_NewRef(Py_None);
        }
    }
    /* modules, actions */
    {
        uint32_t cnt;
        if (ab_u32(&a, o_module, &cnt) < 0 || !(modules = PyList_New(0))) goto fail;
        for (uint32_t k = 0; k < cnt; k++) {
            int64_t b = o_module + 4 + 12 * (int64_t)k;
            PyObject *m = PyDict_New();
            if (!m || aput(m, A_PATH, ab_str_at(&a, b)) < 0 || aput(m, A_CATEGORY, ab_str_at(&a, b + 4)) < 0 ||
                aput(m, A_COUNT, ab_u32o(&a, b + 8)) < 0) {
                Py_XDECREF(m);
                goto fail;
            }
            if (list_add(modules, m) < 0) goto fail;
        }
        if ((int64_t)o_module + 4 + 12 * (int64_t)cnt != o_action) AB_FAIL("action table not right after the module table");
        if (ab_u32(&a, o_action, &cnt) < 0 || !(actions = PyList_New(0))) goto fail;
        for (uint32_t k = 0; k < cnt; k++) {
            int64_t b = o_action + 4 + 12 * (int64_t)k;
            PyObject *m = PyDict_New();
            if (!m || aput(m, A_NODE, ab_i32o(&a, b)) < 0 || aput(m, A_SLOT, ab_str_at(&a, b + 4)) < 0 ||
                aput(m, A_ACTION, ab_str_at(&a, b + 8)) < 0) {
                Py_XDECREF(m);
                goto fail;
            }
            if (list_add(actions, m) < 0) goto fail;
        }
        if ((int64_t)o_action + 4 + 12 * (int64_t)cnt != o_bbid) AB_FAIL("blackboard id not right after the action table");
    }
    if (!(bb_id = ab_unpack(&a, "II", o_bbid))) goto fail;
    if ((int64_t)o_repl != (int64_t)o_bbid + 8) AB_FAIL("replacement table not right after the blackboard id");
    {
        PyObject *head = ab_unpack(&a, "BBHhh", o_repl);
        if (!head) goto fail;
        int64_t rcnt = PyLong_AsLongLong(PyTuple_GET_ITEM(head, 2));
        PyObject *ents = PyList_New(0);
        repl = PyDict_New();
        int bad = !repl || !ents || PyDict_SetItem(repl, AK[A_REPLACED], PyTuple_GET_ITEM(head, 0)) < 0 ||
                  PyDict_SetItem(repl, AK[A_PAD], PyTuple_GET_ITEM(head, 1)) < 0 ||
                  PyDict_SetItem(repl, AK[A_NODE], PyTuple_GET_ITEM(head, 3)) < 0 ||
                  PyDict_SetItem(repl, AK[A_ATTACHMENT], PyTuple_GET_ITEM(head, 4)) < 0;
        for (int64_t k = 0; k < rcnt && !bad; k++)
            if (list_add(ents, ab_unpack(&a, "BBhhh", o_repl + 8 + 8 * k)) < 0) bad = 1;
        if (!bad && PyDict_SetItem(repl, AK[A_ENTRIES], ents) < 0) bad = 1;
        Py_DECREF(head);
        Py_XDECREF(ents);
        if (bad) goto fail;
        if ((int64_t)o_x6c != (int64_t)o_repl + 8 + 8 * rcnt) AB_FAIL("0x6C section not right after the replacement table");
    }
    uint32_t x6c;
    if (ab_u32(&a, o_x6c, &x6c) < 0) goto fail;
    if ((int64_t)o_enum != (int64_t)o_x6c + 4) AB_FAIL("enum table not right after the 0x6C section");
    {
        uint32_t cnt;
        if (ab_u32(&a, o_enum, &cnt) < 0 || !(enums = PyList_New(0))) goto fail;
        for (uint32_t k = 0; k < cnt; k++)
            if (list_add(enums, ab_unpack(&a, "III", o_enum + 4 + 12 * (int64_t)k)) < 0) goto fail;
        if ((int64_t)o_enum + 4 + 12 * (int64_t)cnt != o_str) AB_FAIL("string pool not right after the enum table");
    }
    if (node_end != 0x74 + 0x18 * (int64_t)ncmd + 0x3C * (int64_t)nnode || o_bb != node_end)
        AB_FAIL("blackboard not right after the nodes");

    /* _check_tables_in_order: the tables are laid out owner by owner (what the writer rebuilds), and an empty range
       that starts somewhere else is kept as an "odd" base */
    for (int t = 0; t < 6; t++) {
        int64_t k = 0;
        for (uint32_t i = 0; i < nnode + natt; i++) {
            int in_node = i < nnode;
            int64_t base = in_node ? nr[i].prop[t][0] : att_pr[i - nnode][2 * t];
            int64_t cnt = in_node ? nr[i].prop[t][1] : att_pr[i - nnode][2 * t + 1];
            if (cnt && base != k) AB_FAIL("property table not in owner order");
            if (!cnt && base != k &&
                set_odd(PyList_GET_ITEM(in_node ? nodes : atts, in_node ? i : i - nnode), A_PROP_ODD, PT[t], base) < 0)
                goto fail;
            k += cnt;
        }
        if (k != PyList_GET_SIZE(props[t])) AB_FAIL("property table entries nobody uses");
        int64_t ki = 0, ko = 0;
        for (uint32_t i = 0; i < nnode; i++) {
            PyObject *n = PyList_GET_ITEM(nodes, i);
            int64_t ib = nr[i].io[t][0], ic = nr[i].io[t][1], ob = nr[i].io[t][2], oc = nr[i].io[t][3];
            if ((ic && ib != ki) || (oc && ob != ko)) AB_FAIL("input/output table not in node order");
            if (!ic && ib != ki && set_odd(n, A_IN_ODD, PT[t], ib) < 0) goto fail;
            if (!oc && ob != ko && set_odd(n, A_OUT_ODD, PT[t], ob) < 0) goto fail;
            ki += ic;
            ko += oc;
        }
        if (ki != PyList_GET_SIZE(inputs[t]) || ko != PyList_GET_SIZE(outputs[t]))
            AB_FAIL("input/output table entries nobody uses");
    }
    {
        int64_t k = 0;
        for (uint32_t i = 0; i < nnode; i++) {
            PyObject *n = PyList_GET_ITEM(nodes, i);
            Py_ssize_t na = PyList_GET_SIZE(PyDict_GetItem(n, AK[A_ATTACHMENTS]));
            if (na && nr[i].att_base != k) AB_FAIL("attachment index array not in node order");
            if (!na && nr[i].att_base != k && aput(n, A_ATT_ODD, PyLong_FromUnsignedLong(nr[i].att_base)) < 0)
                goto fail;
            k += na;
        }
        if (k != PyList_GET_SIZE(att_index)) AB_FAIL("attachment index array entries nobody uses");
    }
    for (uint32_t i = 0; i < nnode; i++) {
        int64_t k = 0;
        for (int kind = 0; kind < 10; kind++) {
            if (nr[i].plug[kind][1] != k) {
                PyObject *kk = PyLong_FromLong(kind);
                int r = kk ? set_odd(PyList_GET_ITEM(nodes, i), A_PLUG_ODD, kk, nr[i].plug[kind][1]) : -1;
                Py_XDECREF(kk);
                if (r < 0) goto fail;
            }
            k += nr[i].plug[kind][0];
        }
    }

    res = Py_BuildValue("(kkkkkkOOOOOOOOLOOOOOOOOOkO)", (unsigned long)version, (unsigned long)nquery,
                        (unsigned long)nout, (unsigned long)x54, (unsigned long)x58, (unsigned long)cat, pool_bytes,
                        index, name, category, commands, multi, nodes, bb_files, (long long)bb_end, bb, atts, trans,
                        queries, exb, modules, actions, bb_id, repl, (unsigned long)x6c, enums);
fail:
    /* anything but running out of memory: the Python reader reads it (or raises its own error) */
    if (!res && PyErr_Occurred() && !PyErr_ExceptionMatches(Fallback) && !PyErr_ExceptionMatches(PyExc_MemoryError)) {
        PyErr_Clear();
        fallback("ainb: error");
    }
    PyMem_Free(nr);
    PyMem_Free(att_pr);
    Py_XDECREF(index);
    Py_XDECREF(name);
    Py_XDECREF(category);
    Py_XDECREF(commands);
    for (int t = 0; t < 6; t++) {
        Py_XDECREF(props[t]);
        Py_XDECREF(inputs[t]);
        Py_XDECREF(outputs[t]);
    }
    Py_XDECREF(multi);
    Py_XDECREF(nodes);
    Py_XDECREF(bb);
    Py_XDECREF(bb_files);
    Py_XDECREF(att_index);
    Py_XDECREF(atts);
    Py_XDECREF(trans);
    Py_XDECREF(queries);
    Py_XDECREF(exb);
    Py_XDECREF(modules);
    Py_XDECREF(actions);
    Py_XDECREF(bb_id);
    Py_XDECREF(repl);
    Py_XDECREF(enums);
    Py_XDECREF(pool_bytes);
    if (gc_was) PyGC_Enable();
    return res;
}

/* MSBT read: msbt.Msbt._read_txt2 and _decode, step for step. A message is its text runs (str) and tags (Tag objects,
   made by calling msbt.Tag the way _decode does). Anything _decode would raise on steps aside here (Fallback). */

static PyObject *KW_CLOSE;  /* {"close": True} */

/* the u bytes of control value v at the file's byte order */
static void ms_ctl(unsigned char *out, unsigned v, int u, int big)
{
    for (int i = 0; i < u; i++)
        out[i] = (unsigned char)(big ? (v >> (8 * (u - 1 - i))) : (v >> (8 * i)));
}

static unsigned ms_u16(const unsigned char *p, int big)
{
    return big ? (unsigned)p[0] << 8 | p[1] : p[0] | (unsigned)p[1] << 8;
}

static PyObject *ms_decode(const unsigned char *b, Py_ssize_t n, Py_ssize_t p, int u, int big, const char *codec,
                           const char *errors, PyObject *tag, const unsigned char ctl[3][4])
{
    PyObject *out = PyList_New(0);
    if (!out) return NULL;
    Py_ssize_t start = p;
    for (;;) {
        /* the first control value at a whole character from start (the regex search, skipping split matches) */
        Py_ssize_t k = start;
        int which = -1;
        for (; k >= 0 && k + u <= n; k += u) {
            const unsigned char *c = b + k;
            if (memcmp(c, ctl[0], u) == 0) which = 0;
            else if (memcmp(c, ctl[1], u) == 0) which = 1;
            else if (memcmp(c, ctl[2], u) == 0) which = 2;
            if (which >= 0) break;
        }
        if (which < 0) {
            fallback("msbt: message without a terminating null");
            goto fail;
        }
        if (k > start) {
            PyObject *s = PyUnicode_Decode((const char *)b + start, k - start, codec, errors);
            if (!s || PyList_Append(out, s) < 0) {
                Py_XDECREF(s);
                goto fail;
            }
            Py_DECREF(s);
        }
        if (which == 0) return out;
        PyObject *t;
        if (which == 1) {
            if (k + u + 6 > n) {
                fallback("msbt: tag past the end");
                goto fail;
            }
            unsigned g = ms_u16(b + k + u, big), ty = ms_u16(b + k + u + 2, big), len = ms_u16(b + k + u + 4, big);
            Py_ssize_t lo = k + u + 6, hi = lo + len;
            if (hi > n) hi = n;
            t = PyObject_CallFunction(tag, "IIy#", g, ty, (const char *)b + lo, hi - lo);
            p = k + u + 6 + len;
        } else {
            if (k + u + 4 > n) {
                fallback("msbt: tag past the end");
                goto fail;
            }
            PyObject *args = Py_BuildValue("(II)", ms_u16(b + k + u, big), ms_u16(b + k + u + 2, big));
            t = args ? PyObject_Call(tag, args, KW_CLOSE) : NULL;
            Py_XDECREF(args);
            p = k + u + 4;
        }
        if (!t || PyList_Append(out, t) < 0) {
            Py_XDECREF(t);
            goto fail;
        }
        Py_DECREF(t);
        start = p;
    }
fail:
    Py_DECREF(out);
    return NULL;
}

/* msbt_txt2(body, big, unit, codec, errors, Tag) -> [[segment, ...] per message] */
static PyObject *msbt_txt2(PyObject *self, PyObject *args)
{
    PyObject *body, *tag;
    int big, u;
    const char *codec, *errors;
    if (!PyArg_ParseTuple(args, "OpissO", &body, &big, &u, &codec, &errors, &tag)) return NULL;
    if (u != 1 && u != 2 && u != 4) {
        fallback("msbt: unit");
        return NULL;
    }
    if (!KW_CLOSE) {
        KW_CLOSE = Py_BuildValue("{s:O}", "close", Py_True);
        if (!KW_CLOSE) return NULL;
    }
    Py_buffer view;
    if (PyObject_GetBuffer(body, &view, PyBUF_SIMPLE) < 0) {
        PyErr_Clear();
        fallback("msbt: not a buffer");
        return NULL;
    }
    const unsigned char *b = view.buf;
    Py_ssize_t n = view.len;
    PyObject *res = NULL;
    unsigned char ctl[3][4];
    ms_ctl(ctl[0], 0, u, big);
    ms_ctl(ctl[1], 0x0E, u, big);
    ms_ctl(ctl[2], 0x0F, u, big);
    if (n < 4) {
        fallback("msbt: short TXT2");
        goto done;
    }
    uint32_t cnt = big ? (uint32_t)b[0] << 24 | (uint32_t)b[1] << 16 | (uint32_t)b[2] << 8 | b[3]
                       : b[0] | (uint32_t)b[1] << 8 | (uint32_t)b[2] << 16 | (uint32_t)b[3] << 24;
    if (4 + 4 * (int64_t)cnt > n) {
        fallback("msbt: offset table past the end");
        goto done;
    }
    PyObject *msgs = PyList_New(cnt);
    if (!msgs) goto done;
    for (uint32_t i = 0; i < cnt; i++) {
        const unsigned char *q = b + 4 + 4 * (Py_ssize_t)i;
        uint32_t o = big ? (uint32_t)q[0] << 24 | (uint32_t)q[1] << 16 | (uint32_t)q[2] << 8 | q[3]
                         : q[0] | (uint32_t)q[1] << 8 | (uint32_t)q[2] << 16 | (uint32_t)q[3] << 24;
        PyObject *m = ms_decode(b, n, (Py_ssize_t)o, u, big, codec, errors, tag, (const unsigned char (*)[4])ctl);
        if (!m) {
            Py_DECREF(msgs);
            goto done;
        }
        PyList_SET_ITEM(msgs, i, m);
    }
    res = msgs;
done:
    PyBuffer_Release(&view);
    if (!res && PyErr_Occurred() && !PyErr_ExceptionMatches(Fallback) && !PyErr_ExceptionMatches(PyExc_MemoryError)) {
        PyErr_Clear();
        fallback("msbt: error");
    }
    return res;
}

/* ASTC (LDR) block decode: tools/rando/parity/_astc.py's decode_block, step for step, for whole textures. Every
   block decodes (an illegal or HDR one to magenta, like the Python), so nothing here falls back but bad arguments. */

static const int Q_LEVELS[] = {2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96, 128, 160, 192, 256};
static const int Q_MTQ[][3] = {{1, 0, 0}, {0, 1, 0}, {2, 0, 0}, {0, 0, 1}, {1, 1, 0}, {3, 0, 0}, {1, 0, 1},
                               {2, 1, 0}, {4, 0, 0}, {2, 0, 1}, {3, 1, 0}, {5, 0, 0}, {3, 0, 1}, {4, 1, 0},
                               {6, 0, 0}, {4, 0, 1}, {5, 1, 0}, {7, 0, 0}, {5, 0, 1}, {6, 1, 0}, {8, 0, 0}};
#define NQ 21
static const int COLOUR_LEVELS_C[] = {6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96, 128, 160, 192, 256};
#define NCL 17
static const int WEIGHT_LEVELS_C[2][8] = {{0, 0, 2, 3, 4, 5, 6, 8}, {0, 0, 10, 12, 16, 20, 24, 32}};

static int astc_ready;
static unsigned char TRIT_DEC[256][5], QUINT_DEC[128][3];
static int COLOUR_UNQ_C[NQ][256], WEIGHT_UNQ_C[NQ][32];

static int q_index(int levels)
{
    for (int i = 0; i < NQ; i++)
        if (Q_LEVELS[i] == levels) return i;
    return -1;
}

static int ise_bits_c(int n, int qi)
{
    return n * Q_MTQ[qi][0] + (8 * n + 4) / 5 * Q_MTQ[qi][1] + (7 * n + 2) / 3 * Q_MTQ[qi][2];
}

#define BIT(v, i) (((v) >> (i)) & 1)

static void trits_of(int T, unsigned char t[5])
{
    int C, t4, t3, t2, t1, t0;
    if (((T >> 2) & 7) == 7) {
        C = (((T >> 5) & 7) << 2) | (T & 3);
        t4 = t3 = 2;
    } else {
        C = T & 31;
        if (((T >> 5) & 3) == 3) t4 = 2, t3 = BIT(T, 7);
        else t4 = BIT(T, 7), t3 = (T >> 5) & 3;
    }
    if ((C & 3) == 3) {
        t2 = 2, t1 = BIT(C, 4);
        t0 = (BIT(C, 3) << 1) | (BIT(C, 2) & (1 - BIT(C, 3)));
    } else if (((C >> 2) & 3) == 3) {
        t2 = 2, t1 = 2, t0 = C & 3;
    } else {
        t2 = BIT(C, 4), t1 = (C >> 2) & 3;
        t0 = (BIT(C, 1) << 1) | (BIT(C, 0) & (1 - BIT(C, 1)));
    }
    t[0] = (unsigned char)t0, t[1] = (unsigned char)t1, t[2] = (unsigned char)t2;
    t[3] = (unsigned char)t3, t[4] = (unsigned char)t4;
}

static void quints_of(int Q, unsigned char q[3])
{
    int C, q2, q1, q0;
    if (((Q >> 1) & 3) == 3 && ((Q >> 5) & 3) == 0) {
        q2 = (BIT(Q, 0) << 2) | ((BIT(Q, 4) & (1 - BIT(Q, 0))) << 1) | (BIT(Q, 3) & (1 - BIT(Q, 0)));
        q1 = q0 = 4;
    } else {
        if (((Q >> 1) & 3) == 3) {
            q2 = 4;
            C = (((Q >> 3) & 3) << 3) | ((~(Q >> 5) & 3) << 1) | (Q & 1);
        } else {
            q2 = (Q >> 5) & 3;
            C = Q & 31;
        }
        if ((C & 7) == 5) q1 = 4, q0 = (C >> 3) & 3;
        else q1 = (C >> 3) & 3, q0 = C & 7;
    }
    q[0] = (unsigned char)q0, q[1] = (unsigned char)q1, q[2] = (unsigned char)q2;
}

/* _pattern: a 9- or 7-bit value from a spec bit pattern like "b000b0bb0" (letters: bits of `bits`, a = bit 0) */
static int pattern_c(const char *p, int bits)
{
    int v = 0;
    for (; *p; p++) v = (v << 1) | (*p == '0' ? 0 : (bits >> (*p - 'a')) & 1);
    return v;
}

static int replicate_c(int v, int n, int to)
{
    long long out = 0;
    int have = 0;
    while (have < to) {
        out = (out << n) | v;
        have += n;
    }
    return (int)(out >> (have - to));
}

static int unq_colour_c(int v, int levels)
{
    int qi = q_index(levels), m = Q_MTQ[qi][0];
    if (!Q_MTQ[qi][1] && !Q_MTQ[qi][2]) return replicate_c(v, m, 8);
    int low = v & ((1 << m) - 1), D = v >> m, A = (low & 1) ? 0x1FF : 0;
    const char *pat;
    int C;
    switch (levels) {
    case 6: pat = "000000000", C = 204; break;
    case 10: pat = "000000000", C = 113; break;
    case 12: pat = "b000b0bb0", C = 93; break;
    case 20: pat = "b0000bb00", C = 54; break;
    case 24: pat = "cb000cbcb", C = 44; break;
    case 40: pat = "cb0000cbc", C = 26; break;
    case 48: pat = "dcb000dcb", C = 22; break;
    case 80: pat = "dcb0000dc", C = 13; break;
    case 96: pat = "edcb000ed", C = 11; break;
    case 160: pat = "edcb0000e", C = 6; break;
    default: pat = "fedcb000f", C = 5; break; /* 192 */
    }
    int T = (D * C + pattern_c(pat, low)) ^ A;
    return (A & 0x80) | (T >> 2);
}

static int unq_weight_c(int v, int levels)
{
    int qi = q_index(levels), m = Q_MTQ[qi][0], r;
    if (!Q_MTQ[qi][1] && !Q_MTQ[qi][2]) {
        r = replicate_c(v, m, 6);
    } else if (m == 0) {
        static const int three[] = {0, 32, 63}, five[] = {0, 16, 32, 47, 63};
        r = levels == 3 ? three[v] : five[v];
    } else {
        int low = v & ((1 << m) - 1), D = v >> m, A = (low & 1) ? 0x7F : 0;
        const char *pat;
        int C;
        switch (levels) {
        case 6: pat = "0000000", C = 50; break;
        case 10: pat = "0000000", C = 28; break;
        case 12: pat = "b000b0b", C = 23; break;
        case 20: pat = "b0000b0", C = 13; break;
        default: pat = "cb000cb", C = 11; break; /* 24 */
        }
        int T = (D * C + pattern_c(pat, low)) ^ A;
        r = (A & 0x20) | (T >> 2);
    }
    return r > 32 ? r + 1 : r;
}

static void astc_setup(void)
{
    if (astc_ready) return;
    for (int T = 0; T < 256; T++) trits_of(T, TRIT_DEC[T]);
    for (int Q = 0; Q < 128; Q++) quints_of(Q, QUINT_DEC[Q]);
    for (int i = 0; i < NCL; i++) {
        int lv = COLOUR_LEVELS_C[i], qi = q_index(lv);
        for (int v = 0; v < lv; v++) COLOUR_UNQ_C[qi][v] = unq_colour_c(v, lv);
    }
    for (int qi = 0; qi < NQ && Q_LEVELS[qi] <= 32; qi++)
        for (int v = 0; v < Q_LEVELS[qi]; v++) WEIGHT_UNQ_C[qi][v] = unq_weight_c(v, Q_LEVELS[qi]);
    astc_ready = 1;
}

/* k (<= 32) bits from bit pos of a 128-bit value (bit 0 first); bits past 127 read as 0, like a Python int */
static unsigned bits128(const uint64_t w[2], int pos, int k)
{
    uint64_t v;
    if (k <= 0 || pos >= 128) return 0;
    if (pos >= 64) v = w[1] >> (pos - 64);
    else if (pos == 0) v = w[0];
    else v = (w[0] >> pos) | (w[1] << (64 - pos));
    return (unsigned)(v & ((1ull << k) - 1));
}

static uint64_t rev64(uint64_t v)
{
    uint64_t r = 0;
    for (int i = 0; i < 64; i++) r = (r << 1) | ((v >> i) & 1);
    return r;
}

static void ise_decode_c(const uint64_t w[2], int start, int n, int qi, int *out)
{
    int m = Q_MTQ[qi][0], t = Q_MTQ[qi][1], pos = start, got = 0;
    if (!t && !Q_MTQ[qi][2]) {
        for (int i = 0; i < n; i++, pos += m) out[i] = (int)bits128(w, pos, m);
        return;
    }
    static const int TSPLIT[5][2] = {{0, 2}, {2, 2}, {4, 1}, {5, 2}, {7, 1}}, QSPLIT[3][2] = {{0, 3}, {3, 2}, {5, 2}};
    int group = t ? 5 : 3;
    while (got < n) {
        int k = n - got < group ? n - got : group, lows[5], code = 0;
        for (int i = 0; i < k; i++) {
            int off = t ? TSPLIT[i][0] : QSPLIT[i][0], nb = t ? TSPLIT[i][1] : QSPLIT[i][1];
            lows[i] = (int)bits128(w, pos, m);
            pos += m;
            code |= (int)bits128(w, pos, nb) << off;
            pos += nb;
        }
        for (int i = 0; i < k; i++) out[got + i] = ((t ? TRIT_DEC[code][i] : QUINT_DEC[code][i]) << m) | lows[i];
        got += k;
    }
}

/* block_mode: (W, H, dual plane, weight levels) or 0 for a reserved one */
static int block_mode_c(int bm, int *W, int *Hh, int *D, int *levels)
{
    int R, H, A, B, sel;
    if (bm & 3) {
        R = ((bm >> 4) & 1) | ((bm & 3) << 1);
        H = (bm >> 9) & 1, *D = (bm >> 10) & 1;
        A = (bm >> 5) & 3, B = (bm >> 7) & 3;
        sel = (bm >> 2) & 3;
        if (sel == 0) *W = B + 4, *Hh = A + 2;
        else if (sel == 1) *W = B + 8, *Hh = A + 2;
        else if (sel == 2) *W = A + 2, *Hh = B + 8;
        else if (!((bm >> 8) & 1)) *W = A + 2, *Hh = (B & 1) + 6;
        else *W = (B & 1) + 2, *Hh = A + 2;
    } else {
        if ((bm & 15) == 0) return 0;
        R = ((bm >> 4) & 1) | (((bm >> 2) & 3) << 1);
        H = (bm >> 9) & 1, *D = (bm >> 10) & 1;
        A = (bm >> 5) & 3;
        sel = (bm >> 7) & 3;
        if (sel == 0) *W = 12, *Hh = A + 2;
        else if (sel == 1) *W = A + 2, *Hh = 12;
        else if (sel == 2) {
            *W = A + 6, *Hh = ((bm >> 9) & 3) + 6;
            *D = H = 0;
        } else if (A == 0) *W = 6, *Hh = 10;
        else if (A == 1) *W = 10, *Hh = 6;
        else return 0;
    }
    *levels = WEIGHT_LEVELS_C[H][R];
    return *levels != 0;
}

static int clamp255(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }

static void bts(int a, int b, int *oa, int *ob)
{
    b = (b >> 1) | (a & 0x80);
    a = (a >> 1) & 0x3F;
    if (a & 0x20) a -= 0x40;
    *oa = a, *ob = b;
}

static void set4(int *e, int r, int g, int b, int a) { e[0] = r, e[1] = g, e[2] = b, e[3] = a; }
static void bc4(int *e, int r, int g, int b, int a) { set4(e, (r + b) >> 1, (g + b) >> 1, b, a); }

/* endpoints(cem, v): e0, e1 (RGBA); 0 for an endpoint mode the Python doesn't know */
static int endpoints_c(int cem, const int *v, int *e0, int *e1)
{
    int o1, b0, o3, b2, o5, b4, o7, b6;
    switch (cem) {
    case 0: set4(e0, v[0], v[0], v[0], 255); set4(e1, v[1], v[1], v[1], 255); return 1;
    case 1: {
        int L0 = (v[0] >> 2) | (v[1] & 0xC0), L1 = L0 + (v[1] & 0x3F);
        if (L1 > 255) L1 = 255;
        set4(e0, L0, L0, L0, 255); set4(e1, L1, L1, L1, 255); return 1;
    }
    case 4: set4(e0, v[0], v[0], v[0], v[2]); set4(e1, v[1], v[1], v[1], v[3]); return 1;
    case 5:
        bts(v[1], v[0], &o1, &b0); bts(v[3], v[2], &o3, &b2);
        set4(e0, b0, b0, b0, b2);
        set4(e1, clamp255(b0 + o1), clamp255(b0 + o1), clamp255(b0 + o1), clamp255(b2 + o3)); return 1;
    case 6: case 10: {
        int a0 = cem == 10 ? v[4] : 255, a1 = cem == 10 ? v[5] : 255;
        set4(e0, (v[0] * v[3]) >> 8, (v[1] * v[3]) >> 8, (v[2] * v[3]) >> 8, a0);
        set4(e1, v[0], v[1], v[2], a1); return 1;
    }
    case 8: case 12: {
        int a0 = cem == 12 ? v[6] : 255, a1 = cem == 12 ? v[7] : 255;
        if (v[1] + v[3] + v[5] >= v[0] + v[2] + v[4]) {
            set4(e0, v[0], v[2], v[4], a0); set4(e1, v[1], v[3], v[5], a1);
        } else {
            bc4(e0, v[1], v[3], v[5], a1); bc4(e1, v[0], v[2], v[4], a0);
        }
        return 1;
    }
    case 9: case 13:
        bts(v[1], v[0], &o1, &b0); bts(v[3], v[2], &o3, &b2); bts(v[5], v[4], &o5, &b4);
        if (cem == 13) bts(v[7], v[6], &o7, &b6);
        else o7 = 0, b6 = 255;
        if (o1 + o3 + o5 >= 0) {
            set4(e0, b0, b2, b4, b6);
            set4(e1, clamp255(b0 + o1), clamp255(b2 + o3), clamp255(b4 + o5), clamp255(b6 + o7));
        } else {
            bc4(e0, clamp255(b0 + o1), clamp255(b2 + o3), clamp255(b4 + o5), clamp255(b6 + o7));
            bc4(e1, b0, b2, b4, b6);
        }
        return 1;
    }
    return 0;
}

static uint32_t hash52_c(uint32_t p)
{
    p ^= p >> 15;
    p -= p << 17;
    p += p << 7;
    p += p << 4;
    p ^= p >> 5;
    p += p << 16;
    p ^= p >> 7;
    p ^= p >> 3;
    p ^= p << 6;
    p ^= p >> 17;
    return p;
}

static int partition_of_c(int seed, int x, int y, int z, int count, int small)
{
    if (count == 1) return 0;
    if (small) x <<= 1, y <<= 1, z <<= 1;
    seed += (count - 1) * 1024;
    uint32_t r = hash52_c((uint32_t)seed);
    static const int SH[11] = {0, 4, 8, 12, 16, 20, 24, 28, 18, 22, 26};
    int s[12], sh1, sh2, sh3;
    for (int i = 0; i < 11; i++) s[i] = (int)((r >> SH[i]) & 0xF);
    s[11] = (int)(((r >> 30) | (r << 2)) & 0xF);
    for (int i = 0; i < 12; i++) s[i] *= s[i];
    if (seed & 1) {
        sh1 = (seed & 2) ? 4 : 5;
        sh2 = count == 3 ? 6 : 5;
    } else {
        sh1 = count == 3 ? 6 : 5;
        sh2 = (seed & 2) ? 4 : 5;
    }
    sh3 = (seed & 0x10) ? sh1 : sh2;
    const int shifts[12] = {sh1, sh2, sh1, sh2, sh1, sh2, sh1, sh2, sh3, sh3, sh3, sh3};
    for (int i = 0; i < 12; i++) s[i] >>= shifts[i];
    int a = (int)((s[0] * x + s[1] * y + s[10] * z + (r >> 14)) & 0x3F);
    int b = (int)((s[2] * x + s[3] * y + s[11] * z + (r >> 10)) & 0x3F);
    int c = (int)((s[4] * x + s[5] * y + s[8] * z + (r >> 6)) & 0x3F);
    int d = (int)((s[6] * x + s[7] * y + s[9] * z + (r >> 2)) & 0x3F);
    if (count < 4) d = 0;
    if (count < 3) c = 0;
    if (a >= b && a >= c && a >= d) return 0;
    if (b >= c && b >= d) return 1;
    if (c >= d) return 2;
    return 3;
}

static void fill(unsigned char *out, int n, int r, int g, int b, int a)
{
    for (int i = 0; i < n; i++, out += 4) out[0] = (unsigned char)r, out[1] = (unsigned char)g,
                                          out[2] = (unsigned char)b, out[3] = (unsigned char)a;
}

/* one block's bw * bh RGBA texels, row by row */
static void astc_block(const unsigned char *blk, int bw, int bh, unsigned char *out)
{
    uint64_t w[2], rv[2];
    int n = bw * bh;
    memcpy(&w[0], blk, 8);
    memcpy(&w[1], blk + 8, 8);
    if ((w[0] & 0x1FF) == 0x1FC) {
        if ((w[0] >> 9) & 1) goto illegal;
        fill(out, n, (int)((w[1] >> 8) & 0xFF), (int)((w[1] >> 24) & 0xFF), (int)((w[1] >> 40) & 0xFF),
             (int)((w[1] >> 56) & 0xFF));
        return;
    }
    int W, Hh, D, wlev;
    if (!block_mode_c((int)(w[0] & 0x7FF), &W, &Hh, &D, &wlev)) goto illegal;
    int P = (int)((w[0] >> 11) & 3) + 1, nweights = W * Hh * (D + 1), wq = q_index(wlev);
    if (nweights > 64 || (D && P == 4)) goto illegal;
    int wbits = ise_bits_c(nweights, wq);
    if (wbits < 24 || wbits > 96) goto illegal;
    int extra = 0, start, part, cems[4];
    if (P == 1) {
        cems[0] = (int)((w[0] >> 13) & 15);
        start = 17;
        part = 0;
    } else {
        part = (int)((w[0] >> 13) & 0x3FF);
        int cemf = (int)((w[0] >> 23) & 0x3F);
        start = 29;
        if ((cemf & 3) == 0) {
            for (int i = 0; i < P; i++) cems[i] = cemf >> 2;
        } else {
            extra = 3 * P - 4;
            int full = cemf | ((int)bits128(w, 128 - wbits - extra, extra) << 6), base = (full & 3) - 1;
            for (int i = 0; i < P; i++)
                cems[i] = ((base + ((full >> (2 + i)) & 1)) << 2) | ((full >> (2 + P + 2 * i)) & 3);
        }
    }
    int nvals = 0;
    for (int i = 0; i < P; i++) {
        int c = cems[i];
        if (c == 2 || c == 3 || c == 7 || c == 11 || c == 14 || c == 15) goto illegal;
        nvals += 2 * ((c >> 2) + 1);
    }
    if (nvals > 18) goto illegal;
    int avail = 128 - start - wbits - extra - (D ? 2 : 0), cq = -1;
    for (int i = NCL - 1; i >= 0; i--) {
        int qi = q_index(COLOUR_LEVELS_C[i]);
        if (ise_bits_c(nvals, qi) <= avail) {
            cq = qi;
            break;
        }
    }
    if (cq < 0) goto illegal;
    int ccs = D ? (int)bits128(w, 128 - wbits - extra - 2, 2) : -1;
    int vals[18], weights[64], unq[18], eps[4][2][4];
    ise_decode_c(w, start, nvals, cq, vals);
    rv[0] = rev64(w[1]), rv[1] = rev64(w[0]);
    ise_decode_c(rv, 0, nweights, wq, weights);
    for (int i = 0; i < nvals; i++) unq[i] = COLOUR_UNQ_C[cq][vals[i]];
    for (int i = 0, k = 0; i < P; i++) {
        if (!endpoints_c(cems[i], unq + k, eps[i][0], eps[i][1])) goto illegal;
        k += 2 * ((cems[i] >> 2) + 1);
    }
    int wu[64];
    for (int i = 0; i < nweights; i++) wu[i] = WEIGHT_UNQ_C[wq][weights[i]];
    int Ds = (1024 + bw / 2) / (bw - 1), Dt = (1024 + bh / 2) / (bh - 1), small = n < 31;
    for (int t = 0; t < bh; t++) {
        for (int s = 0; s < bw; s++, out += 4) {
            int gs = (Ds * s * (W - 1) + 32) >> 6, gt = (Dt * t * (Hh - 1) + 32) >> 6;
            int js = gs >> 4, fs = gs & 15, jt = gt >> 4, ft = gt & 15;
            int w11 = (fs * ft + 8) >> 4, w10 = ft - w11, w01 = fs - w11, w00 = 16 - fs - ft + w11;
            int tw[2];
            for (int p = 0; p <= D; p++) {
#define G(i, j) ((i) < W && (j) < Hh ? wu[((j) * W + (i)) * (D + 1) + p] : 0)
                tw[p] = (G(js, jt) * w00 + G(js + 1, jt) * w01 + G(js, jt + 1) * w10 + G(js + 1, jt + 1) * w11 + 8)
                        >> 4;
#undef G
            }
            int pi = partition_of_c(part, s, t, 0, P, small);
            for (int ch = 0; ch < 4; ch++) {
                int wc = (D && ch == ccs) ? tw[1] : tw[0];
                out[ch] = (unsigned char)((eps[pi][0][ch] * (64 - wc) + eps[pi][1][ch] * wc + 32) >> 6);
            }
        }
    }
    return;
illegal:
    fill(out, n, 255, 0, 255, 255);
}

/* astc_decode(data, bw, bh) -> bytes: bh * bw RGBA texels (row by row) of each 16-byte block of data in turn */
static PyObject *astc_decode(PyObject *self, PyObject *args)
{
    Py_buffer b;
    int bw, bh;
    if (!PyArg_ParseTuple(args, "y*ii", &b, &bw, &bh)) return NULL;
    if (bw < 2 || bh < 2 || bw > 12 || bh > 12 || b.len % 16) {
        PyBuffer_Release(&b);
        fallback("astc_decode: not whole blocks of a size we know");
        return NULL;
    }
    astc_setup();
    Py_ssize_t nb = b.len / 16, per = (Py_ssize_t)bw * bh * 4;
    PyObject *res = PyBytes_FromStringAndSize(NULL, nb * per);
    if (res) {
        unsigned char *o = (unsigned char *)PyBytes_AS_STRING(res);
        const unsigned char *d = (const unsigned char *)b.buf;
        Py_BEGIN_ALLOW_THREADS
        for (Py_ssize_t i = 0; i < nb; i++) astc_block(d + 16 * i, bw, bh, o + per * i);
        Py_END_ALLOW_THREADS
    }
    PyBuffer_Release(&b);
    return res;
}

/* ASTC 4x4 encode: tools/rando/parity/_astc_encode.py's encode_block for one block, step for step, with the same
   float math in the same order. Python's sum() of floats is compensated (Neumaier), so PySum does what it does. */

#pragma fp_contract(off) /* no fused multiply-adds: every product and sum rounds the way Python's do */

typedef struct {
    double hi, lo;
    int any;
} PySum;

static void ps_add(PySum *s, double x)
{
    if (!s->any) { /* sum() starts from the int 0: 0 + x, then the compensated loop from there */
        s->hi = 0.0 + x, s->lo = 0.0, s->any = 1;
        return;
    }
    double t = s->hi + x;
    if (fabs(s->hi) >= fabs(x)) s->lo += (s->hi - t) + x;
    else s->lo += (x - t) + s->hi;
    s->hi = t;
}

static double ps_get(const PySum *s)
{
    if (!s->any) return 0.0;
    if (s->lo != 0.0 && isfinite(s->lo)) return s->hi + s->lo;
    return s->hi;
}

static int COLOUR_Q_C[NQ][256];
static int enc_ready, ENC_BM[2], ENC_CQ[2];

static void enc_setup(void)
{
    if (enc_ready) return;
    astc_setup();
    for (int i = 0; i < NCL; i++) {
        int lv = COLOUR_LEVELS_C[i], qi = q_index(lv);
        for (int c = 0; c < 256; c++) {
            int best = 0;
            for (int j = 1; j < lv; j++)
                if (abs(COLOUR_UNQ_C[qi][j] - c) < abs(COLOUR_UNQ_C[qi][best] - c)) best = j;
            COLOUR_Q_C[qi][c] = best;
        }
    }
    static const int LAYOUT[2][2] = {{0, 8}, {1, 4}};
    for (int l = 0; l < 2; l++) {
        int dual = LAYOUT[l][0], wlev = LAYOUT[l][1];
        ENC_BM[l] = -1;
        for (int bm = 0; bm < 2048 && ENC_BM[l] < 0; bm++) {
            int W, Hh, D, lv;
            if (block_mode_c(bm, &W, &Hh, &D, &lv) && W == 4 && Hh == 4 && D == dual && lv == wlev) ENC_BM[l] = bm;
        }
        int wbits = ise_bits_c(16 * (dual + 1), q_index(wlev)), avail = 128 - 17 - wbits - (dual ? 2 : 0);
        ENC_CQ[l] = -1;
        for (int i = NCL - 1; i >= 0 && ENC_CQ[l] < 0; i--)
            if (ise_bits_c(8, q_index(COLOUR_LEVELS_C[i])) <= avail) ENC_CQ[l] = q_index(COLOUR_LEVELS_C[i]);
    }
    enc_ready = 1;
}

/* quantise_colour */
static int quantise_c(double c, int qi)
{
    double r = nearbyint(c); /* round(): halves to even, as the default rounding mode does */
    int i = r < 0 ? 0 : r > 255 ? 255 : (int)r;
    return COLOUR_Q_C[qi][i];
}

/* _axis and _ends: the two end points along the weighted principal axis of the npts points (n values each) */
static void ends_c(const double pts[16][4], const double *wts, int n, double *e0, double *e1)
{
    double mean[4], cov[4][4], axis[4] = {1.0, 1.0, 1.0, 1.0}, v[4], proj[16];
    PySum s = {0};
    for (int p = 0; p < 16; p++) ps_add(&s, wts[p]);
    double tw = ps_get(&s);
    if (tw == 0.0) tw = 1.0;
    for (int k = 0; k < n; k++) {
        PySum m = {0};
        for (int p = 0; p < 16; p++) ps_add(&m, pts[p][k] * wts[p]);
        mean[k] = ps_get(&m) / tw;
    }
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            PySum c = {0};
            for (int p = 0; p < 16; p++) ps_add(&c, (pts[p][i] - mean[i]) * (pts[p][j] - mean[j]) * wts[p]);
            cov[i][j] = ps_get(&c);
        }
    for (int it = 0; it < 12; it++) {
        double m = 0.0;
        for (int i = 0; i < n; i++) {
            PySum c = {0};
            for (int j = 0; j < n; j++) ps_add(&c, cov[i][j] * axis[j]);
            v[i] = ps_get(&c);
            if (i == 0 || fabs(v[i]) > m) m = fabs(v[i]);
        }
        if (m < 1e-9) break;
        for (int i = 0; i < n; i++) axis[i] = v[i] / m;
    }
    PySum ns = {0};
    for (int k = 0; k < n; k++) ps_add(&ns, axis[k] * axis[k]);
    double norm = ps_get(&ns);
    if (norm == 0.0) norm = 1.0;
    int np = 0;
    for (int p = 0; p < 16; p++) {
        if (!(wts[p] > 0)) continue;
        PySum c = {0};
        for (int k = 0; k < n; k++) ps_add(&c, (pts[p][k] - mean[k]) * axis[k]);
        proj[np++] = ps_get(&c) / norm;
    }
    if (!np) {
        for (int k = 0; k < n; k++) e0[k] = e1[k] = mean[k];
        return;
    }
    double lo = proj[0], hi = proj[0];
    for (int p = 1; p < np; p++) {
        if (proj[p] < lo) lo = proj[p];
        if (proj[p] > hi) hi = proj[p];
    }
    for (int k = 0; k < n; k++) e0[k] = mean[k] + axis[k] * lo, e1[k] = mean[k] + axis[k] * hi;
}

/* ise_encode into the 128-bit value w from bit pos on; the bit count */
static int ise_put(uint64_t w[2], int pos, unsigned v, int k)
{
    v &= (1u << k) - 1;
    for (int i = 0; i < k; i++)
        if ((v >> i) & 1) w[(pos + i) >> 6] |= 1ull << ((pos + i) & 63);
    return pos + k;
}

static int ise_encode_c(uint64_t w[2], int pos, const int *vals, int n, int qi)
{
    int m = Q_MTQ[qi][0], t = Q_MTQ[qi][1];
    if (!t && !Q_MTQ[qi][2]) {
        for (int i = 0; i < n; i++) pos = ise_put(w, pos, (unsigned)vals[i], m);
        return pos;
    }
    static const int TSPLIT[5][2] = {{0, 2}, {2, 2}, {4, 1}, {5, 2}, {7, 1}}, QSPLIT[3][2] = {{0, 3}, {3, 2}, {5, 2}};
    int group = t ? 5 : 3;
    for (int g = 0; g < n; g += group) {
        int k = n - g < group ? n - g : group, keep = 0, code = -1;
        for (int i = 0; i < k; i++) keep += t ? TSPLIT[i][1] : QSPLIT[i][1];
        for (int c = 0; c < (1 << keep) && code < 0; c++) { /* _enc_table: the first code with these digits */
            int ok = 1;
            for (int i = 0; i < k && ok; i++)
                ok = (t ? TRIT_DEC[c][i] : QUINT_DEC[c][i]) == (vals[g + i] >> m);
            if (ok) code = c;
        }
        if (code < 0) return -1;
        for (int i = 0; i < k; i++) {
            pos = ise_put(w, pos, (unsigned)vals[g + i], m);
            pos = ise_put(w, pos, (unsigned)code >> (t ? TSPLIT[i][0] : QSPLIT[i][0]), t ? TSPLIT[i][1] : QSPLIT[i][1]);
        }
    }
    return pos;
}

/* _encode: the block for 16 RGBA texels in layout l (0: one plane, 8 weight levels; 1: two planes, 4 levels) */
static int encode_c(const unsigned char *tx, int l, unsigned char out[16])
{
    int dual = l, wlev = l ? 4 : 8, wq = q_index(wlev), cq = ENC_CQ[l], nweights = 16 * (dual + 1);
    int wbits = ise_bits_c(nweights, wq);
    double cw[16], pts[16][4], e0[4], e1[4];
    for (int p = 0; p < 16; p++) cw[p] = (double)(tx[4 * p + 3] + 1) / 256.0;
    if (dual) {
        int amin = 255, amax = 0;
        for (int p = 0; p < 16; p++) {
            for (int k = 0; k < 3; k++) pts[p][k] = tx[4 * p + k];
            if (tx[4 * p + 3] < amin) amin = tx[4 * p + 3];
            if (tx[4 * p + 3] > amax) amax = tx[4 * p + 3];
        }
        ends_c(pts, cw, 3, e0, e1);
        e0[3] = amin, e1[3] = amax;
    } else {
        double w2[16];
        for (int p = 0; p < 16; p++) {
            for (int k = 0; k < 4; k++) pts[p][k] = tx[4 * p + k];
            w2[p] = cw[p] + 0.25;
        }
        ends_c(pts, w2, 4, e0, e1);
    }
    int q0[4], q1[4], u0[4], u1[4], pal[8][4], weights[32];
    for (int c = 0; c < 4; c++) q0[c] = quantise_c(e0[c], cq), q1[c] = quantise_c(e1[c], cq);
    const int *unq = COLOUR_UNQ_C[cq];
    if (unq[q1[0]] + unq[q1[1]] + unq[q1[2]] < unq[q0[0]] + unq[q0[1]] + unq[q0[2]])
        for (int c = 0; c < 4; c++) {
            int x = q0[c];
            q0[c] = q1[c], q1[c] = x;
        }
    for (int c = 0; c < 4; c++) u0[c] = unq[q0[c]], u1[c] = unq[q1[c]];
    for (int i = 0; i < wlev; i++)
        for (int c = 0; c < 4; c++) {
            int wt = WEIGHT_UNQ_C[wq][i];
            pal[i][c] = (u0[c] * (64 - wt) + u1[c] * wt + 32) >> 6;
        }
    int nw = 0;
    for (int p = 0; p < 16; p++) {
        int r = tx[4 * p], g = tx[4 * p + 1], b = tx[4 * p + 2], a = tx[4 * p + 3], bi = 0, ai = 0;
        double best = 0.0;
        long long abest = 0;
        for (int i = 0; i < wlev; i++) {
            long long d = (long long)(pal[i][0] - r) * (pal[i][0] - r) + (long long)(pal[i][1] - g) * (pal[i][1] - g)
                          + (long long)(pal[i][2] - b) * (pal[i][2] - b);
            long long da = (long long)(pal[i][3] - a) * (pal[i][3] - a);
            double rgb = cw[p] * (double)d;
            if (dual) {
                if (i == 0 || rgb < best) best = rgb, bi = i;
                if (i == 0 || da < abest) abest = da, ai = i;
            } else {
                double both = rgb + (double)da;
                if (i == 0 || both < best) best = both, bi = i;
            }
        }
        weights[nw++] = bi;
        if (dual) weights[nw++] = ai;
    }
    uint64_t w[2] = {(uint64_t)ENC_BM[l] | (12ull << 13), 0}, wi[2] = {0, 0};
    int vals[8] = {q0[0], q1[0], q0[1], q1[1], q0[2], q1[2], q0[3], q1[3]};
    if (ise_encode_c(w, 17, vals, 8, cq) < 0) return 0;
    if (dual) ise_put(w, 128 - wbits - 2, 3, 2);
    int nb = ise_encode_c(wi, 0, weights, nweights, wq);
    if (nb != wbits) return 0;
    for (int i = 0; i < nb; i++) /* weights fill the block from the top, bit-reversed */
        if ((wi[i >> 6] >> (i & 63)) & 1) w[(127 - i) >> 6] |= 1ull << ((127 - i) & 63);
    memcpy(out, &w[0], 8);
    memcpy(out + 8, &w[1], 8);
    return 1;
}

/* _error: the block's squared error against the texels, colour counted by how much it shows */
static double error_c(const unsigned char *tx, const unsigned char blk[16])
{
    unsigned char got[64];
    astc_block(blk, 4, 4, got);
    PySum s = {0};
    for (int p = 0; p < 16; p++) {
        long long d = 0;
        for (int c = 0; c < 3; c++) d += (long long)(got[4 * p + c] - tx[4 * p + c]) * (got[4 * p + c] - tx[4 * p + c]);
        long long da = (long long)(got[4 * p + 3] - tx[4 * p + 3]) * (got[4 * p + 3] - tx[4 * p + 3]);
        ps_add(&s, (double)(tx[4 * p + 3] + 1) / 256.0 * (double)d + (double)da);
    }
    return ps_get(&s);
}

/* astc_encode4(texels) -> (16 bytes, squared error): encode_block for 16 RGBA texels (64 bytes, row by row) */
static PyObject *astc_encode4(PyObject *self, PyObject *arg)
{
    Py_buffer b;
    if (PyObject_GetBuffer(arg, &b, PyBUF_SIMPLE) < 0) return NULL;
    if (b.len != 64) {
        PyBuffer_Release(&b);
        fallback("astc_encode4: not 16 RGBA texels");
        return NULL;
    }
    unsigned char tx[64], best[16], blk[16];
    memcpy(tx, b.buf, 64);
    PyBuffer_Release(&b);
    enc_setup();
    if (ENC_BM[0] < 0 || ENC_BM[1] < 0 || ENC_CQ[0] < 0 || ENC_CQ[1] < 0) {
        fallback("astc_encode4: no layout");
        return NULL;
    }
    int clear = 1;
    for (int p = 0; p < 16; p++) clear &= tx[4 * p + 3] == 0;
    double err = 0.0;
    if (clear) {
        unsigned char zero[64] = {0};
        if (!encode_c(zero, 0, best)) goto bad;
        return Py_BuildValue("(y#d)", (const char *)best, (Py_ssize_t)16, 0.0);
    }
    for (int l = 0; l < 2; l++) {
        if (!encode_c(tx, l, blk)) goto bad;
        double e = error_c(tx, blk);
        if (l == 0 || e < err) {
            err = e;
            memcpy(best, blk, 16);
        }
    }
    return Py_BuildValue("(y#d)", (const char *)best, (Py_ssize_t)16, err);
bad:
    fallback("astc_encode4: a value the encoder can't place");
    return NULL;
}

/* init(U32, I64, U64, F64, Bin, HashDict): romtools' value classes, so values come out as the same types */
static PyObject *init(PyObject *self, PyObject *args)
{
    PyObject *t[6];
    if (!PyArg_ParseTuple(args, "OOOOOO", &t[0], &t[1], &t[2], &t[3], &t[4], &t[5])) return NULL;
    PyObject **dst[6] = {&U32_t, &I64_t, &U64_t, &F64_t, &Bin_t, &HashDict_t};
    for (int i = 0; i < 6; i++) {
        Py_INCREF(t[i]);
        Py_XSETREF(*dst[i], t[i]);
    }
    Py_RETURN_NONE;
}

static PyMethodDef methods[] = {
    {"init", init, METH_VARARGS, "init(U32, I64, U64, F64, Bin, HashDict)"},
    {"byml_load", byml_load, METH_O, "byml_load(data) -> (big, version, root)"},
    {"byml_dump", byml_dump, METH_VARARGS, "byml_dump(root, version, big) -> bytes"},
    {"evfl_parse", evfl_parse, METH_O,
     "evfl_parse(data) -> (ptr_slots, str_slots, version, reloc_off, file_size, flowcharts, timelines)"},
    {"ainb_parse", ainb_parse, METH_O, "ainb_parse(data) -> Ainb._parse's attributes, in order"},
    {"msbt_txt2", msbt_txt2, METH_VARARGS, "msbt_txt2(body, big, unit, codec, errors, Tag) -> messages"},
    {"astc_decode", astc_decode, METH_VARARGS, "astc_decode(data, bw, bh) -> RGBA bytes of every 16-byte block"},
    {"astc_encode4", astc_encode4, METH_O, "astc_encode4(16 RGBA texels) -> (16-byte ASTC 4x4 block, error)"},
    {NULL, NULL, 0, NULL},
};

static int exec_module(PyObject *m)
{
    Fallback = PyErr_NewException("_rotfast.Fallback", NULL, NULL);
    if (!Fallback || PyModule_AddObjectRef(m, "Fallback", Fallback) < 0) return -1;
    return PyModule_AddIntConstant(m, "VERSION", 1);
}

static PyModuleDef_Slot slots[] = {
    {Py_mod_exec, exec_module},
    {Py_mod_multiple_interpreters, Py_MOD_MULTIPLE_INTERPRETERS_NOT_SUPPORTED},  /* it keeps objects in globals */
    {0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_rotfast", NULL, 0, methods, slots};

PyMODINIT_FUNC PyInit__rotfast(void)
{
    return PyModuleDef_Init(&module);
}
