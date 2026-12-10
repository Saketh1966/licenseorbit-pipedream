import { axios } from "@pipedream/platform";

export default defineComponent({
  name: "Audit Dormant SaaS Licenses",
  description: "Fetch LicenseOrbit seat telemetry and identify reclaimable dormant or over-tiered seats.",
  version: "0.1.0",
  props: {
    apiBaseUrl: { type: "string", label: "LicenseOrbit API Base URL" },
    apiKey: { type: "string", secret: true, label: "LicenseOrbit X-API-Key" },
    inactivityCutoffDays: { type: "integer", default: 45 },
  },
  async run({ $ }) {
    const response = await axios($, {
      method: "POST",
      url: `${this.apiBaseUrl}/licenses/audit`,
      headers: { "X-API-Key": this.apiKey },
      data: {
        run_id: `PD-AUDIT-${new Date().toISOString()}`,
        dormancy_days_threshold: this.inactivityCutoffDays,
      },
    });
    $.export("summary", response);
    return response;
  },
});
