// `sdk` soxtasi: chaqiruvlar yozib boriladi, kv xotirada, fetch navbatdagi tayyor javobni beradi
export const calls = { api: [], tasks: [], fetch: [] };
export const store = new Map();
export const replies = [];
export const rows = new Map();
export const failures = {};
export function reset() {
  calls.api.length = calls.tasks.length = calls.fetch.length = replies.length = 0;
  store.clear();
  for (const all of Object.values(tables)) all.clear();
}
const copy = (value) => JSON.parse(JSON.stringify(value));
export const kv = {
  delete: async (key) => store.delete(key),
  get: async (key) => (store.has(key) ? copy(store.get(key)) : null),
  set: async (key, value) => void store.set(key, copy(value)),
  add: async (key, value) => !store.has(key) && Boolean(store.set(key, copy(value))),
  compareAndSwap: async (key, expected, value) => {
    const now = store.has(key) ? copy(store.get(key)) : null;
    if (JSON.stringify(now) !== JSON.stringify(expected)) return { ok: false, value: now };
    store.set(key, copy(value));
    return { ok: true, value };
  },
  list: async ({ prefix }) => ({ keys: [...store.keys()].filter((key) => key.startsWith(prefix)), cursor: null }),
};
const results = {
  getFileContent: () => new Uint8Array([1, 2, 3]),
  sendDocument: () => ({ message_id: 77, document: { file_id: 'DOC' } }),
};
export const api = new Proxy({}, {
  get: (_, method) => async (params) => {
    calls.api.push([method, params]);
    if (failures[method]?.length) throw failures[method].shift();
    return results[method]?.(params) ?? {};
  },
});
export const tasks = { enqueue: async (name, input, options) => void calls.tasks.push([name, copy(input), options]) };
export async function fetch(url, options) {
  calls.fetch.push([url, options]);
  const [status, body] = replies.shift() ?? [500, ''];
  const text = typeof body === 'string' ? body : JSON.stringify(body);
  return { status, ok: status >= 200 && status < 300, text: async () => text, json: async () => JSON.parse(text) };
}
export class EndpointError extends Error {
  constructor(message, parameters) { super(message); this.parameters = parameters; }
}
export class InputFile { constructor(bytes, name, options) { Object.assign(this, { bytes, name, ...options }); } }
export class FormData { parts = {}; append(name, value) { this.parts[name] = value; } }

// Baza soxtasi: jadvallar xotirada, `rows` = tasks. Faqat ishlatiladigan amallar
const column = (type) => (name) => {
  const self = { name, type };
  for (const step of ['notNull', 'unique']) self[step] = () => self;
  self.default = (value) => { self.value = value; return self; };
  self.primaryKey = (options) => { self.primary = true; self.auto = options?.autoIncrement; return self; };
  return self;
};
export const text = column('text'), integer = column('integer'), boolean = column('boolean'), json = column('json');
export const index = () => ({ on: () => ({}) });
export const table = (name, columns) => {
  for (const [key, col] of Object.entries(columns)) col.key = key;
  return Object.assign(Object.create({ $name: name }), columns);
};
const tables = { tasks: rows };
export const tableRows = (name) => (tables[name] ??= new Map());
const primaryOf = (t) => Object.values(t).find((col) => col.primary);
const compare = (test) => (col, value) => (row) => row[col.key] != null && test(row[col.key], value);
export const sql = ([text]) => ({ excluded: text.split('.')[1] });
export const notInArray = (col, values) => (row) => !values.includes(row[col.key]);
export const eq = compare((a, b) => a === b), gt = compare((a, b) => a > b), gte = compare((a, b) => a >= b);
export const lt = compare((a, b) => a < b), ne = compare((a, b) => a !== b);
export const inArray = (col, values) => (row) => values.includes(row[col.key]);
export const and = (...tests) => (row) => tests.every((test) => test(row));
export const asc = (col) => (a, b) => (a[col.key] > b[col.key]) - (a[col.key] < b[col.key]);
export const desc = (col) => (a, b) => asc(col)(b, a);
const query = (run, one) => {
  const self = { all: async () => run(), run: async () => run(), get: async () => run()[0] ?? null, then: (ok, no) => Promise.resolve().then(run).then(ok, no) };
  return Object.assign(self, one);
};
export const db = {
  select: () => ({ from: (t) => {
    let test = () => true, sort = null, max = Infinity;
    const self = query(() => {
      const found = [...tableRows(t.$name).values()].filter(test);
      return copy((sort ? found.sort(sort) : found).slice(0, max));
    });
    return Object.assign(self, {
      where: (next) => { test = next; return self; }, orderBy: (next) => { sort = typeof next === 'function' ? next : asc(next); return self; }, limit: (next) => { max = next; return self; },
    });
  } }),
  insert: (t) => ({ values: (given) => {
    let clash = () => { throw new Error('UNIQUE'); }, back = false;
    const run = () => {
      const all = tableRows(t.$name), key = primaryOf(t).key, done = [];
      for (const value of [given].flat()) {
        const row = Object.fromEntries(Object.values(t).map((col) => [col.key, value[col.key] ?? col.value ?? null]));
        if (primaryOf(t).auto) row[key] ??= Math.max(0, ...all.keys()) + 1;
        const twin = all.get(row[key]) ?? (key !== 'id' ? [...all.values()].find((old) => old.id === row.id) : undefined);
        if (twin) { if (clash(twin, row)) done.push(twin); } else { all.set(row[key], copy(row)); done.push(row); }
      }
      return back ? copy(done) : { rowsAffected: done.length };
    };
    const self = query(run);
    return Object.assign(self, {
      onConflictDoUpdate: ({ set }) => {
        clash = (old, fresh) => Object.assign(old, copy(Object.fromEntries(Object.entries(set).map(([key, value]) => [key, value?.excluded ? fresh[key] : value]))));
        return self;
      },
      onConflictDoNothing: () => { clash = () => null; return self; },
      returning: () => { back = true; return self; },
    });
  } }),
  update: (t) => ({ set: (set) => ({ where: (test) => {
    let back = false;
    const self = query(() => {
      const done = [...tableRows(t.$name).values()].filter(test);
      for (const row of done) Object.assign(row, copy(set));
      return back ? copy(done) : { rowsAffected: done.length };
    });
    return Object.assign(self, { returning: () => { back = true; return self; } });
  } }) }),
  delete: (t) => ({ where: (test) => query(() => {
    const all = tableRows(t.$name), gone = [...all].filter(([, row]) => test(row));
    for (const [key] of gone) all.delete(key);
    return { rowsAffected: gone.length };
  }) }),
};
