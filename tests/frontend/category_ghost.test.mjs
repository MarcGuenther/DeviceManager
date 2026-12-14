// Ziehen zwischen Kategoriegruppen: schemenhafte Gruppen hängen am Ende.
// Statt DOM eine Attrappe mit genau dem, was _showCategoryTargets braucht.

import assert from "node:assert/strict";
import { test } from "node:test";

import { Panel } from "./panel.mjs";

class FakeNode {
  constructor(kind, ghost = false) {
    this.dataset = kind ? { entGroup: kind } : {};
    this.ghost = ghost;
    this.blocked = false;
    this.parent = null;
    this.classList = { add: (name) => (this.blocked ||= name === "cat-blocked") };
  }

  after(node) {
    const siblings = this.parent.children;
    node.parent = this.parent;
    siblings.splice(siblings.indexOf(this) + 1, 0, node);
  }
}

class FakeContainer {
  constructor(kinds) {
    this.children = [];
    for (const kind of kinds) this.append(new FakeNode(kind));
  }

  append(node) {
    node.parent = this;
    this.children.push(node);
  }

  querySelectorAll() {
    return this.children.filter((node) => node.dataset.entGroup);
  }

  // Beschreibung: Gruppe, „+“ für schemenhaft, „-“ für gesperrt, „·“ für keine Gruppe
  get shape() {
    return this.children.map((n) => (n.dataset.entGroup || "·") + (n.ghost ? "+" : "") + (n.blocked ? "-" : ""));
  }
}

const panel = new Panel();
panel._ghostGroup = (kind) => new FakeNode(kind, true);
const show = (scope, targets) => panel._showCategoryTargets({ scope, targets: new Map(targets) });

test("Baum: fehlende Gruppen am Ende, vorhandene bleiben stehen", () => {
  // Sensor ohne Kategorie: Steuerelemente gesperrt, Konfiguration und Diagnose fehlen
  const list = new FakeContainer(["control", "sensor", null]);
  const device = { querySelector: () => list };
  show(device, [["config", "config"], ["diagnostic", "diagnostic"]]);
  assert.deepEqual(list.shape, ["control-", "sensor-", "config+", "diagnostic+", "·"]);
});

test("Baum: fehlende Gruppe vor einer vorhandenen kommt trotzdem ans Ende", () => {
  // Sensor in Diagnose: Sensoren fehlt und gehört eigentlich vor Diagnose
  const list = new FakeContainer(["control", "diagnostic"]);
  show({ querySelector: () => list }, [["sensor", null], ["config", "config"]]);
  assert.deepEqual(list.shape, ["control-", "diagnostic-", "sensor+", "config+"]);
});

test("Geräteseite: fehlende Karten nach der letzten Gruppenkarte", () => {
  const page = new FakeContainer(["sensor", "diagnostic"]);
  panel._main = page;
  show(page, [["sensor", null], ["config", "config"]]);
  assert.deepEqual(page.shape, ["sensor", "diagnostic-", "config+"]);
});
