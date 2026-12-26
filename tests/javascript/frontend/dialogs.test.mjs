// Gerätedialoge: Das Namensfeld lässt nicht mehr Zeichen zu, als das Backend annimmt.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { NAME_MAX } from "../../../custom_components/device_manager/javascript/frontend/panel/constants.js";
import { DialogsMixin } from "../../../custom_components/device_manager/javascript/frontend/panel/dialogs.js";
import { Panel } from "./panel.mjs";

const DialogPanel = DialogsMixin(Panel);
const maxLength = (html, attr) => {
  const input = html.match(/<input[^>]*>/g).find((tag) => tag.includes(attr));
  return Number(input.match(/maxlength="(\d+)"/)[1]);
};

const infoDialog = (name) => {
  const panel = new DialogPanel();
  panel._device = () => ({ id: "hue1", name, own: false });
  return panel._deviceInfoDialogParts({ deviceId: "hue1", values: { name }, reset: new Set() }, "").body;
};

test("NAME_MAX ist die Grenze aus checked_name.py", () => {
  const source = readFileSync(new URL("../../../custom_components/device_manager/python/framework/naming/checked_name.py", import.meta.url), "utf8");
  assert.equal(NAME_MAX, Number(source.match(/NAME_MAX_LENGTH: Final = (\d+)/)[1]));
});

test("Neues Gerät: Name begrenzt, Hersteller und Modell nicht", () => {
  const { body } = new DialogPanel()._newDeviceDialogParts({ view: "areas", name: "", manufacturer: "", model: "" }, "");
  assert.equal(maxLength(body, 'id="dlg-name"'), NAME_MAX);
  assert.equal(maxLength(body, 'id="dlg-manufacturer"'), 250);
  assert.equal(maxLength(body, 'id="dlg-model"'), 250);
});

test("Geräteinformation: Name begrenzt, Hersteller nicht", () => {
  const body = infoDialog("Nachttischlampe");
  assert.equal(maxLength(body, 'data-field="name"'), NAME_MAX);
  assert.equal(maxLength(body, 'data-field="manufacturer"'), 250);
});

test("Ein längerer Name der Integration steht ungekürzt im Feld", () => {
  const name = "x".repeat(NAME_MAX + 10);
  assert.ok(infoDialog(name).includes(`value="${name}"`));
});
