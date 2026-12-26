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

test("Karte: nur Dienste haben die Zeile Gerätetyp", () => {
  const card = (dev) => new DevicePanel([dev])._dpInfoCard(dev);
  assert.match(card({ ...HUE, entry_type: "service" }), /<th>Gerätetyp<\/th><td>Dienst<\/td>/);
  assert.doesNotMatch(card({ ...HUE, entry_type: null }), /Gerätetyp/);
});

test("Dialog: Verbunden über und Gerätetyp nur bei eigenen Geräten", () => {
  assert.doesNotMatch(open(HUE)._dialogHost.innerHTML, /via_device_id|entry_type/);
  const html = open(OWN, [HUE])._dialogHost.innerHTML;
  assert.match(html, /<select data-field="via_device_id">/);
  assert.match(html, /<option value="hue1" >Lampe<\/option>/);
  assert.doesNotMatch(html, /<option value="own1"/); // nicht über sich selbst
  assert.match(html, /<option value="" selected>Gerät<\/option><option value="service" >Dienst<\/option>/);
});

test("Dialog: Verweis auf ein zusammengefasstes Gerät bleibt sichtbar und lässt sich leeren", async () => {
  const panel = open({ ...OWN, via_device_id: "weg1" });
  assert.match(panel._dialogHost.innerHTML, /<option value="weg1" selected>/);
  panel._dialog.values.via_device_id = "";
  await panel._saveDeviceInfo();
  assert.deepEqual(panel.sent, [{ type: "device_manager/device/update_info", device_id: "own1", key: "via_device_id", value: null }]);
});

test("Speichern: nur Geändertes, die prüfbaren Werte zuerst", async () => {
  const panel = open(OWN, [HUE]);
  Object.assign(panel._dialog.values, { model: "M1", via_device_id: "hue1", entry_type: "service" });
  await panel._saveDeviceInfo();
  assert.deepEqual(panel.sent.map((msg) => [msg.key, msg.value]), [["via_device_id", "hue1"], ["entry_type", "service"], ["model", "M1"]]);
  assert.equal(panel._dialog, null);
});

test("Neues Gerät: Gerätetyp mit Vorgabe Gerät, Dienst wird gesendet", async () => {
  const panel = new DevicePanel([]);
  panel._openDialog({ type: "new-device", view: "areas", name: "Wetter", manufacturer: "", model: "", entryType: "" });
  assert.match(panel._dialogHost.innerHTML, /<select id="dlg-entry-type"><option value="" selected>Gerät/);
  panel._onDialogInput({ target: { id: "dlg-entry-type", value: "service" } });
  await panel._createDevice();
  assert.equal(panel.sent[0].entry_type, "service");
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
