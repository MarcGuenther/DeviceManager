// Panel ohne Browser: die Mixins auf eine leere Klasse statt auf HTMLElement.
// device-manager-panel.js selbst meldet das Element beim Browser an und lässt
// sich deshalb in Node nicht laden; was die Mixins von dort brauchen, steht hier.

import { InteractionMixin } from "../../../custom_components/device_manager/javascript/frontend/panel/interaction.js";
import { MainAreaMixin } from "../../../custom_components/device_manager/javascript/frontend/panel/main-area.js";
import { TreeMixin } from "../../../custom_components/device_manager/javascript/frontend/panel/tree.js";

class Base {
  _escape(value) {
    return String(value ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
    );
  }
}

export const Panel = [TreeMixin, MainAreaMixin, InteractionMixin].reduce((B, mixin) => mixin(B), Base);

/** Änderung einer Eigenschaft wie aus ``ServicePanel.overview``. */
export const change = (attr, original, desired, current) => ({
  attr,
  original,
  desired,
  current,
  original_known: true,
  applied: desired === current,
});
