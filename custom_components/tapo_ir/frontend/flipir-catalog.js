// Only use the ordinary Sniffer actions. Never touch promoted devices or commands.
import { uniqueNames, validName } from "./flipir-ui.js?v=2.3.1";

const stale = "The Sniffer remote changed. Review the latest capture again.";
const isIR = (row) => row?.source === "sniffed" && (row.medium ?? "ir") === "ir";
const heard = (row, receiver) =>
  isIR(row) && Array.isArray(row.last_heard_by) && row.last_heard_by.includes(receiver);

export async function readCatalog(send, data) {
  const { device_id, signals } = data.catalog;
  const remote = await send({ type: "hair/unknown/device", device_id });
  if (!device_id || remote?.id !== device_id || !isIR(remote) || remote.dismissed ||
      !Array.isArray(remote.signals) || remote.signals.some(s => !s?.id))
    throw Error(stale);
  const byId = new Map(remote.signals.map((s) => [s.id, s]));
  if (!signals.length || byId.size !== remote.signals.length ||
      new Set(signals.map((s) => s.id)).size !== signals.length) throw Error(stale);
  const rows = signals.map(({ id, fingerprint }) => {
    const row = byId.get(id);
    if (!fingerprint || !heard(row, data.receiver) || row.fingerprint !== fingerprint)
      throw Error(stale);
    return row;
  });
  return { remote, rows };
}

export function planNames({ remote, rows }, view) {
  const changes = [];
  const old = remote.label || "";
  const name = view.selected?.name;
  // HAIR uses numbered placeholders but doesn't mark their provenance.
  // Renaming a nonempty title always requires a separate user selection.
  if (validName(name) && (!old || /^Remote [0-9]+$/.test(old)) && old !== name) {
    changes.push({ key: "remote", old, value: name, checked: !old });
  }
  const labels = uniqueNames(view.labels, (i) => rows[i] && !rows[i].alias,
    remote.signals.map((s) => s.alias));
  rows.forEach((row, i) => {
    if (labels[i]) changes.push({
      key: "button-" + row.id, id: row.id, index: i, value: labels[i], checked: true,
    });
  });
  return changes;
}

export async function applyNames(send, data, view, selected, current, interrupted) {
  let done = 0;
  const beforeWrite = () => {
    if (!current()) throw Error(stale);
    if (interrupted()) throw Error("New capture. Review the remaining names.");
  };
  try {
    for (const [i, change] of selected.entries()) {
      beforeWrite();
      const fresh = await readCatalog(send, data);
      beforeWrite();
      const plan = planNames(fresh, view);
      // Check the whole remaining selection before starting or continuing a batch.
      if (selected.slice(i).some((c) => !plan.some((p) =>
        p.key === c.key && p.old === c.old && p.value === c.value)))
        throw Error(stale);
      const { device_id } = data.catalog;
      let response;
      try {
        response = await send(change.id
          ? { type: "hair/unknown/signal/set-alias", device_id, signal_id: change.id, alias: change.value }
          : { type: "hair/unknown/rename", device_id, label: change.value });
      } catch (err) {
        if (!interrupted()) throw err;
      }
      // A new capture stops further writes. Still reconcile the in-flight
      // request against the original group while this visit is active.
      if (!current()) throw Error(stale);
      const { remote, rows } = await readCatalog(send, data);
      done = selected.slice(0, i + 1).filter((c) =>
        (c.id ? rows[c.index]?.alias : remote.label) === c.value).length;
      if ((change.id ? response?.alias : response?.label) !== change.value)
        throw Error("HAIR did not confirm the name.");
      if (done !== i + 1)
        throw Error("The saved name could not be verified.");
    }
    return { done };
  } catch (error) {
    return { done, error: error.message || "Could not verify the Sniffer names." };
  }
}

// Only explicitly requested signals from this HAIR group and receiver.
// Keep the original live order so the current button is still unambiguous.
export async function compareSaved(send, data) {
  const { remote, rows } = await readCatalog(send, data);
  const found = new Set(rows.map((r) => r.id));
  const signals = [], codes = [];
  let budget = 1_900_000, omitted = 0;
  const include = (row) => {
    const pwm = Math.round(1_000_000 / row.frequency);
    const t = row.raw_timings;
    if (!Number.isInteger(pwm) || pwm < 17 || pwm > 49 ||
        !Array.isArray(t) || t.length < 3 || t.length > 4096 ||
        t.some((n) => !Number.isSafeInteger(n) || !n || Math.abs(n) > 2_000_000) ||
        !row.fingerprint || codes.length >= 128) return false;
    const pulse = t.map(Math.abs).join(",");
    if (pulse.length > 40960 || pulse.length > budget) return false;
    budget -= pulse.length;
    signals.push({ id: row.id, fingerprint: row.fingerprint });
    codes.push({ pwm, pulse });
    return true;
  };
  for (const row of rows) if (!include(row)) throw Error("A current recording is unavailable.");
  for (const row of remote.signals) {
    if (found.has(row.id) || !heard(row, data.receiver)) continue;
    if (!include(row)) omitted++;
  }
  if (codes.length === rows.length) throw Error("No other saved buttons from this receiver.");
  const result = await send({
    type: "tapo_ir/reference", entry_id: data.entry_id, action: "match", codes,
  });
  return {
    ...data, result, omitted, active: rows.length - 1, savedCount: codes.length - rows.length,
    catalog: { device_id: remote.id, signals },
  };
}
