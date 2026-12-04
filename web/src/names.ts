// Readable names for rule codes, shown next to the code itself.

const REASON_NAMES: Record<string, string> = {
  BLOCKED_THEN_RELEASED: "Blocked, then released (MRBR)",
  CLEARED_BEFORE_GR: "Cleared before goods receipt",
  VALUE_EXCEEDS_GR: "Invoiced above received value",
  INVOICE_BEFORE_GR: "Invoice before GR (GR-based IV)",
  UNEXPECTED_INVOICE: "Invoice on consignment",
  RETRO_PO: "After-the-fact PO",
  SOD_CREATE_RECEIVE: "Same person created and received",
  SOD_CREATE_INVOICE: "Same person created and invoiced",
  CHANGE_AFTER_GR: "Price/qty changed after GR",
  CHANGE_AFTER_IR: "Price/qty changed after invoice",
};
export const reasonName = (code: string) => REASON_NAMES[code] ?? code;

const FINDING_NAMES: Record<string, string> = {
  BP_DUPLICATE_NAME: "Same name, several vendor numbers",
  BP_MISSING_NAME: "Vendor without a name",
  BP_INACTIVE: "Inactive vendors (archive)",
  OPEN_PO: "Open POs, goods not received",
  GR_NOT_INVOICED: "Received, not invoiced (GR/IR)",
  INVOICED_NOT_RECEIVED: "Invoiced, not received (GR/IR)",
  OPEN_AP_ITEM: "Vendor open items, not cleared",
  STALE_PO: "Stale POs (close first)",
  ORPHAN_GR_CANCEL: "GR reversal without a GR",
  ORPHAN_CLEARING: "Clearing without an invoice",
  ACTIVITY_AFTER_DELETE: "Postings after deletion",
};
export const findingName = (code: string) => FINDING_NAMES[code] ?? code;
