// Browser history (IndexedDB) for deployments without a server database.
import type { CheckResult } from "../types/api";

const STORE = "checks";

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("evidence-tribunal", 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: "id" });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function run<T>(mode: IDBTransactionMode, action: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE, mode);
    const request = action(transaction.objectStore(STORE));
    transaction.oncomplete = () => { db.close(); resolve(request.result); };
    transaction.onerror = () => { db.close(); reject(transaction.error); };
  });
}

export const browserHistory = {
  async save(result: CheckResult): Promise<void> {
    await run("readwrite", (s) => s.put(result)).catch(() => undefined); // private windows may refuse
  },
  async list(): Promise<CheckResult[]> {
    const rows = await run<CheckResult[]>("readonly", (s) => s.getAll()).catch(() => []);
    return rows.sort((a, b) => b.checked_at.localeCompare(a.checked_at));
  },
  async clear(): Promise<void> {
    await run("readwrite", (s) => s.clear()).catch(() => undefined);
  },
};
