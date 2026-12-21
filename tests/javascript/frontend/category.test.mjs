// Ziehen zwischen Kategoriegruppen: welche Gruppen sind erlaubt?

import assert from "node:assert/strict";
import { test } from "node:test";

import { Panel } from "./panel.mjs";

const panel = new Panel();
const targets = (...ents) => Object.fromEntries(panel._categoryTargets(ents));

test("Sensor ohne Kategorie darf nach Konfiguration und Diagnose", () => {
  assert.deepEqual(targets({ id: "sensor.power", category: null }), { config: "config", diagnostic: "diagnostic" });
});

test("Sensor in Diagnose darf zurück zu Sensoren, nicht zu Steuerelementen", () => {
  assert.deepEqual(targets({ id: "binary_sensor.door", category: "diagnostic" }), { sensor: null, config: "config" });
});

test("Ereignis gehört ohne Kategorie zu Ereignissen", () => {
  assert.deepEqual(targets({ id: "event.button", category: "config" }), { event: null, diagnostic: "diagnostic" });
});

test("Mehrere Entitäten: nur Gruppen, die für alle passen und etwas ändern", () => {
  // Licht und Sensor haben verschiedene Domänengruppen, Diagnose ändert bei beiden nichts
  assert.deepEqual(targets({ id: "light.lamp", category: "diagnostic" }, { id: "sensor.power", category: "diagnostic" }), {
    config: "config",
  });
  // Diagnose ändert beim Licht etwas, deshalb erlaubt
  assert.deepEqual(targets({ id: "light.lamp", category: null }, { id: "sensor.power", category: "diagnostic" }), {
    config: "config",
    diagnostic: "diagnostic",
  });
});
