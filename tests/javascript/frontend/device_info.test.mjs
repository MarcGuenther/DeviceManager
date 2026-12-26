// Dialog und Karte „Geräteinformation“: URL, „Verbunden über“ und Gerätetyp.

import assert from "node:assert/strict";
import { test } from "node:test";

import { DevicePageMixin } from "../../../custom_components/device_manager/javascript/frontend/panel/device-page.js";
import { DialogActionsMixin } from "../../../custom_components/device_manager/javascript/frontend/panel/dialog-actions.js";
import { DialogsMixin } from "../../../custom_components/device_manager/javascript/frontend/panel/dialogs.js";
import { Panel } from "./panel.mjs";

const HUE = {
  id: "hue1",
  name: "Lampe",
  own: false,
  info: { configuration_url: "http://hue.local" },
  overridden: ["configuration_url"],
  info_original: { configuration_url: null },
};
const OWN = { id: "own1", name: "Eigenes", own: true, info: {}, overridden: [], via_device_id: null, entry_type: null };

/** Panel mit Geräten; `reject` ist der Schlüssel, den das Backend ablehnt. */
class DevicePanel extends DialogsMixin(DialogActionsMixin(DevicePageMixin(Panel))) {
  constructor(devices, reject = null) {
    super();
    this._data = { devices };
    this.sent = [];
    this._hass = {
      callWS: async (msg) => {
        if (msg.key && msg.key === reject) throw { message: "abgelehnt" };
        this.sent.push(msg);
      },
    };
    this._dialogHost = { innerHTML: "", querySelector: () => null, querySelectorAll: () => [] };
  }
  _device(id) {
    return this._data.devices.find((dev) => dev.id === id);
  }
  _errMsg(err) {
    return err.message;
  }
  async _load() {
    if (this._dialog) this._renderDialog(); // wie _renderAll
  }
}

const open = (dev, others = [], reject = null) => {
  const panel = new DevicePanel([dev, ...others], reject);
  panel._openDeviceInfoDialog(dev.id);
  return panel;
};

test("Karte: URL aus den Infos als Link, nicht als Text", () => {
  const html = new DevicePanel([HUE])._dpInfoCard(HUE);
  assert.match(html, /<th>Konfiguration<\/th>/);
  assert.match(html, /href="http:\/\/hue\.local"/);
  assert.doesNotMatch(html, /Konfigurations-URL/);
});

test("Dialog: überschriebene URL eines fremden Geräts hat ↺", () => {
  const html = open(HUE)._dialogHost.innerHTML;
  assert.match(html, /data-field="configuration_url"\s+value="http:\/\/hue\.local"/);
  assert.match(html, /data-action="dlg-info-reset" data-key="configuration_url"/);
});

test("Abgelehnte URL: nichts gespeichert, Dialog bleibt mit Eingaben und Meldung offen", async () => {
  const panel = open(OWN, [], "configuration_url");
  Object.assign(panel._dialog.values, { model: "M1", configuration_url: "tv.local" });
  await panel._saveDeviceInfo();
  await panel._load();
  assert.deepEqual(panel.sent, []);
  assert.match(panel._dialogHost.innerHTML, /id="dlg-error">abgelehnt</);
  assert.match(panel._dialogHost.innerHTML, /value="tv\.local"/);
});
