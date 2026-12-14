// ⇄-Übersicht: eine Zeile je Entität mit Gerät und Kategorie.

import assert from "node:assert/strict";
import { test } from "node:test";

import { change, Panel } from "./panel.mjs";

const names = { hue1: { name: "Nachttischlampe", exists: true }, plug1: { name: "Shelly 2PM", exists: true } };
const table = (rows) => new Panel()._fmt(names, "unbekannt").entityTable(rows);
const cells = (html) => [...html.matchAll(/<td>([\s\S]*?)<\/td>/g)].map((m) => m[1].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim());

const row = (fields) => ({ registry_id: "r1", entity_id: "sensor.power", name: "Leistung", exists: true, merged: false, device: null, category: null, ...fields });

test("Verschoben und Kategorie geändert: eine Zeile mit beidem", () => {
  const html = table([
    row({ device: change("device_id", "plug1", "hue1", "hue1"), category: change("entity_category", null, "diagnostic", "diagnostic") }),
  ]);
  assert.equal((html.match(/<tr>/g) || []).length, 2); // Kopf und eine Zeile
  assert.deepEqual(cells(html), ["Leistung sensor.power", "Shelly 2PM → Nachttischlampe", "Sensoren → Diagnose", ""]);
  assert.match(html, /dt-ok/);
  assert.doesNotMatch(html, /in HA:/);
});

test("Nicht überschriebene Eigenschaft zeigt einen Strich", () => {
  const html = table([row({ device: change("device_id", "plug1", "hue1", "hue1") })]);
  assert.equal(cells(html)[2], "—");
});

test("Weicht HA ab, steht der Wert aus HA darunter und die Zeile warnt", () => {
  const html = table([row({ category: change("entity_category", null, "diagnostic", null) })]);
  assert.equal(cells(html)[2], "Sensoren → Diagnose in HA: Sensoren");
  assert.match(html, /dt-warn/);
});

test("Gerät durch Zusammenfassen bekommt das Zeichen dafür", () => {
  const html = table([row({ merged: true, device: change("device_id", "plug1", "hue1", "hue1") })]);
  assert.match(html, /Durch Zusammenfassen/);
});
