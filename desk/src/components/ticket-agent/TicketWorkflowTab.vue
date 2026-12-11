<template>
  <div class="flex flex-1 flex-col overflow-y-auto px-5 py-4">
    <div v-if="workflow.loading" class="flex items-center justify-center py-8">
      <Button :loading="true" variant="ghost" size="lg" />
    </div>
    <template v-else-if="data?.workflow">
      <!-- Header -->
      <div class="mb-4 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span class="text-lg font-semibold text-ink-gray-8">
            {{ data.workflow.name || __(data.workflow.doctype) }}
          </span>
          <Badge
            v-if="data.workflow.status"
            :label="data.workflow.status.label"
            :theme="data.workflow.status.color"
            variant="subtle"
          />
        </div>
        <div class="flex items-center gap-2">
          <Button
            v-if="data.workflow.name ? form?.perms?.write && isDirty : form?.perms?.create"
            :label="data.workflow.name ? __('Save') : __('Create')"
            variant="solid"
            :loading="saveDoc.loading"
            @click="save"
          />
          <Button
            v-for="transition in sortedActions"
            :key="transition.action"
            :label="__(transition.action)"
            :theme="isReject(transition) ? 'red' : undefined"
            :variant="isReject(transition) ? 'subtle' : 'solid'"
            :disabled="isDirty || saveDoc.loading || applyAction.loading"
            :loading="applyAction.loading"
            @click="applyAction.submit({ ticket: ticketId, action: transition.action })"
          >
            <template v-if="showsCheck(transition)" #prefix>
              <LucideCheck class="h-4 w-4" />
            </template>
          </Button>
          <span v-if="isDirty && workflowActions.data?.length" class="text-sm text-ink-gray-5">
            {{ __('Save changes before choosing an action.') }}
          </span>
        </div>
      </div>

      <!-- What this stage still needs before it can move on. Shown up here,
           not only in the refusal toast, so the next step is known before an
           action is tried. -->
      <div
        v-if="activeHints.length"
        class="mb-4 flex flex-col gap-1.5 rounded border border-outline-amber-1 bg-surface-amber-1 px-3 py-2 text-sm text-ink-gray-7"
      >
        <div
          v-for="hint in activeHints"
          :key="hint.text"
          class="flex items-center justify-between gap-3"
        >
          <span>{{ hint.text }}</span>
          <Button
            v-if="hint.tab"
            size="sm"
            variant="subtle"
            :label="__('Go to {0}', [hint.tab])"
            @click="activeTab = hint.tab"
          />
        </div>
      </div>

      <!-- Verification prompt -->
      <div
        v-if="showVerificationBanner"
        class="mb-4 rounded border border-outline-amber-1 bg-surface-amber-1 px-3 py-2 text-sm text-ink-gray-7"
      >
        {{ verificationBannerText }}
      </div>

      <!-- Editable form -->
      <div v-if="formMeta.loading" class="flex items-center justify-center py-8">
        <Button :loading="true" variant="ghost" size="lg" />
      </div>
      <template v-else-if="form">
        <TabButtons
          v-if="tabButtons.length > 1"
          class="mb-4 self-start"
          :buttons="tabButtons"
          v-model="activeTab"
        />
        <template v-for="tab in visibleTabs" :key="tab.label">
          <div v-show="tab.label === activeTab" class="flex flex-col gap-5">
            <div
              v-for="(section, si) in visibleSections(tab.sections)"
              :key="si"
              class="flex flex-col gap-3"
            >
              <div
                v-if="section.label"
                class="text-sm font-medium text-ink-gray-6 border-b pb-1"
              >
                {{ section.label }}
              </div>
              <div
                class="grid gap-x-6 items-start"
                :class="spansFullWidth(section) ? 'grid-cols-1' : 'grid-cols-2'"
              >
                <div
                  v-for="(column, ci) in visibleColumns(section.columns)"
                  :key="ci"
                  class="flex flex-col gap-3"
                >
                  <FieldControl
                    v-for="field in column"
                    :key="field.fieldname"
                    :field="field"
                    :modelValue="values[field.fieldname]"
                    :doc="values"
                    :fields="form?.fields || []"
                    :disabled="isDisabled(field)"
                    :required="isRequired(field)"
                    :error="fieldErrors[field.fieldname]"
                    :rowEditable="form?.row_editable?.[field.fieldname]"
                    :rowEditableByRow="form?.row_editable_by_row?.[field.fieldname]"
                    :columnValues="form?.link_values?.[field.fieldname]"
                    :fixedRows="(form?.fixed_rows || []).includes(field.fieldname)"
                    :missingRequired="field.fieldname === 'actions' ? form?.missing_required : undefined"
                    @update:modelValue="(v) => setValue(field, v)"
                  />
                </div>
              </div>
            </div>
          </div>
        </template>
        <div
          v-show="activeTab === HISTORY_TAB"
          class="flex flex-col gap-4"
        >
          <div
            v-if="history.loading"
            class="text-base text-ink-gray-5"
          >
            {{ __("Loading…") }}
          </div>
          <div
            v-else-if="!history.data?.length"
            class="text-base text-ink-gray-5"
          >
            {{ __("Nothing has been changed yet.") }}
          </div>
          <div
            v-for="entry in history.data || []"
            :key="entry.name"
            class="flex flex-col gap-2 border-b pb-3 last:border-b-0"
          >
            <div class="flex items-center gap-2">
              <UserAvatar
                size="sm"
                :name="entry.user"
                :expand="true"
                :strong="true"
              />
              <span class="text-sm text-ink-gray-5">
                {{ dayjs(entry.timestamp).format("DD MMM YYYY, hh:mm a") }}
              </span>
            </div>
            <div class="flex flex-col gap-1 pl-8">
              <div
                v-for="change in entry.changes"
                :key="change.fieldname"
                class="text-base text-ink-gray-7"
              >
                <span class="text-ink-gray-5">{{ change.label }}:</span>
                <span v-if="change.old" class="line-through text-ink-gray-5">
                  {{ change.old }}
                </span>
                <span v-else class="text-ink-gray-5">{{ __("empty") }}</span>
                <span class="text-ink-gray-5">&rarr;</span>
                <span class="font-medium">{{ change.new || __("empty") }}</span>
              </div>
            </div>
          </div>
        </div>
      </template>
    </template>
    <div v-else class="flex flex-1 items-center justify-center">
      <p class="text-base text-ink-gray-5">
        {{ __("No workflow configured for this ticket category") }}
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { TicketSymbol } from "@/types";
import { __ } from "@/translation.ts";
import FieldControl from "@/components/ticket-agent/FieldControl.vue";
import UserAvatar from "@/components/UserAvatar.vue";
import { globalStore } from "@/stores/globalStore";
import {
  Badge,
  Button,
  TabButtons,
  call,
  createResource,
  dayjs,
  toast,
} from "frappe-ui";
import { computed, inject, reactive, ref, watch } from "vue";
import LucideCheck from "~icons/lucide/check";

const ticket = inject(TicketSymbol);
// Provided by TicketAgent: reloads the ticket, its assignees and its activity
// feed together. A workflow save can change all three.
const refreshTicket = inject<() => void>("refreshTicket", () => {});
const ticketId = computed(() => String(ticket.value?.doc?.name));
const { $dialog } = globalStore();

// Not a field tab — it reports on the document rather than editing it.
const HISTORY_TAB = __("History");

const workflow = createResource({
  url: "philips_captial.api.get_ticket_workflow_doc",
  params: { ticket: ticketId.value },
  auto: true,
  cache: ["ticket_workflow", ticketId.value],
});

const data = computed(() => workflow.data);

const values = reactive<Record<string, any>>({});
// Fields the server refused on the last save, by fieldname. A field stays
// marked until the user gives it a value, then goes back to normal.
const fieldErrors = reactive<Record<string, string>>({});
const pristine = ref<Record<string, any>>({});
const activeTab = ref("");

const formMeta = createResource({
  url: "philips_captial.api.get_form_meta",
  params: { ticket: ticketId.value },
  auto: true,
  onSuccess(res: any) {
    Object.keys(values).forEach((k) => delete values[k]);
    // A new form starts from the doctype's own defaults, not from nothing.
    // `values` is empty until an application exists, so without this a
    // field declared `default: 1` renders unticked and saves 0 — the
    // server never sees the field it defaulted, because the form sends
    // what it holds. The IB copy checkbox is the case that matters: it is
    // meant to be on unless an agent turns it off.
    const defaults: Record<string, any> = {};
    for (const field of res.fields || []) {
      if (field.default !== undefined && field.default !== null) {
        defaults[field.fieldname] =
          field.fieldtype === "Check" ? Number(field.default) : field.default;
      }
    }
    Object.assign(values, defaults, res.values || {});
    enforceCaseTypeApprovals(res.doctype);
    liveHints.value = null;
    // A new case has no saved rows yet; ask the server which teams it will
    // consult so the cards are on screen before the first save.
    if (res.live_preview && !res.name) runPreview(true);
    // Pristine is what the form was born with, defaults included: an
    // untouched new form is not dirty, and Save stays offered only because
    // the document does not exist yet.
    pristine.value = JSON.parse(JSON.stringify({ ...defaults, ...(res.values || {}) }));
    if (!activeTab.value && res.fields?.length) {
      activeTab.value = firstTabLabel(res.fields);
    }
  },
});

// Who changed what, from Frappe's own Version rows. Lazy: the tab is a
// reference view, so it is not worth a request until someone opens it.
const history = createResource({
  url: "philips_captial.api.get_history",
  params: { ticket: ticketId.value },
  auto: false,
});

// Save is offered only for a new doc, or once a field actually differs from
// what was loaded — an untouched form has nothing to save.
const isDirty = computed(() => {
  const base = pristine.value;
  const keys = new Set([...Object.keys(base), ...Object.keys(values)]);
  for (const k of keys) {
    const a = base[k] ?? "";
    const b = values[k] ?? "";
    if (JSON.stringify(a) !== JSON.stringify(b)) return true;
  }
  return false;
});

const form = computed(() => formMeta.data);

// Server-computed to-dos for this stage, plus the action types still to be
// Verified. A remarks hint clears as soon as the box holds text, without
// waiting for the save; the server still checks it when the action is chosen.
interface StageHint {
  text: string;
  tab?: string;
  field?: string;
}
const activeHints = computed<StageHint[]>(() => {
  // The server's answer to the values on screen replaces the hints it sent
  // with the form, so a hint clears as soon as the field behind it is fixed.
  const hints: StageHint[] = (liveHints.value ?? form.value?.hints ?? []).filter(
    (h: StageHint) => !h.field || !String(values[h.field] ?? "").trim()
  );
  const missing: string[] = form.value?.missing_required || [];
  if (missing.length) {
    hints.push({
      text: __("Mark {0} Verified in Action History before moving this request on.", [
        missing.join(", "),
      ]),
      tab: form.value?.fields?.find((f: any) => f.fieldname === "actions")
        ? actionHistoryTab.value
        : undefined,
    });
  }
  return hints;
});

// The tab holding the Action History table.
const actionHistoryTab = computed(() => {
  const tab = tabs.value.find((t) =>
    t.sections.some((s) => hasActionHistory(s))
  );
  return tab?.label;
});

const workflowActions = createResource({
  url: "philips_captial.api.get_workflow_actions",
  params: { ticket: ticketId.value },
  auto: true,
});
interface WorkflowTransition {
  action: string;
  next_state?: string;
  team?: string | null;
}

// "Reject" and the per-team "Reject DP" style actions of Account Closure.
function isReject(t: WorkflowTransition): boolean {
  return t.next_state === "Rejected" || /^Reject\b/.test(t.action || "");
}

function showsCheck(t: WorkflowTransition): boolean {
  return !isReject(t) && /Verif|Approve/.test(t.action || "");
}

// Reject always comes last; otherwise keep the server's order.
const sortedActions = computed<WorkflowTransition[]>(() => {
  const list: WorkflowTransition[] = workflowActions.data || [];
  return [
    ...list.filter((t) => !isReject(t)),
    ...list.filter((t) => isReject(t)),
  ];
});

const VERIFICATION_STATUSES = [
  "CSS Verification",
  "Compliance Pending",
  "Risk Pending",
  "Settlement Pending",
  "HOD Pending",
];

// The banner points at the step that closes verification: Complete when it is
// offered, otherwise the first non-Reject action (e.g. Approve).
const primaryAction = computed(
  () =>
    sortedActions.value.find((t) => t.next_state === "Completed") ??
    sortedActions.value.find((t) => !isReject(t))
);

const showVerificationBanner = computed(() => {
  // The Action History "mark Verified" instruction belongs to Stock Transfer.
  // Account Closure has statuses of the same names but decides on its own
  // cards, so the banner would send the agent to a step that does not exist.
  if (form.value?.doctype !== "Stock Transfer Request") return false;
  const status = data.value?.workflow?.status;
  const label = status?.label ?? status?.value ?? status;
  return (
    typeof label === "string" &&
    VERIFICATION_STATUSES.includes(label) &&
    !!primaryAction.value
  );
});

const verificationBannerText = computed(() => {
  const action = primaryAction.value;
  if (!action) return "";
  const team = action.team;
  return team
    ? __(
        "Verification required from {0}. Add an Action History entry with remarks, set its status to Verified, save, then choose '{1}' above.",
        [team, action.action]
      )
    : __(
        "Verification required. Add an Action History entry with remarks, set its status to Verified, save, then choose '{0}' above.",
        [action.action]
      );
});

const applyAction = createResource({
  url: "philips_captial.api.apply_workflow_action",
  onSuccess() {
    toast.success(__("Workflow updated"));
    clearFieldErrors();
    workflow.reload();
    formMeta.reload();
    workflowActions.reload();
    if (history.data) history.reload();
    refreshTicket?.();
  },
  onError(error: any) {
    // A refusal that names fields (the signature, the reason, a missing
    // document) is shown like a refused save: those fields are outlined in
    // red and the tab holding the first one opens. Anything else is a toast.
    const body = (error?.messages?.length ? error.messages : [error?.message].filter(Boolean)).join("");
    if (body.includes("data-field=")) {
      const heading = body.match(/^\s*<h4[^>]*>(.*?)<\/h4>/i);
      markInvalidFields(heading ? body.slice(heading[0].length) : body, true);
      $dialog({
        title: heading ? heading[1].trim() : __("This case cannot move on yet"),
        html: heading ? body.slice(heading[0].length) : body,
        size: "md",
        actions: [{ label: __("Got it"), variant: "solid" }],
      });
    } else {
      toast.error((error?.messages || [error?.message || __("Workflow action failed")]).join(" "));
    }
    workflowActions.reload();
    // The refusal may name something this stage still needs; refresh the
    // top bar so it is shown there too, not only in the toast.
    formMeta.reload();
  },
});

// ---- layout: fields -> tabs -> sections -> columns ----
interface Section {
  label: string;
  depends_on?: string;
  columns: any[][];
}
interface Tab {
  label: string;
  depends_on?: string;
  sections: Section[];
}

function firstTabLabel(fields: any[]): string {
  return fields[0]?.fieldtype === "Tab Break" ? fields[0].label : __("Details");
}

const tabs = computed<Tab[]>(() => {
  const out: Tab[] = [];
  let tab: Tab | null = null;
  let section: Section | null = null;

  const startSection = (label: string, depends_on?: string) => {
    section = { label, depends_on, columns: [[]] };
    tab!.sections.push(section);
  };

  for (const f of form.value?.fields || []) {
    if (f.fieldtype === "Tab Break") {
      tab = { label: f.label, depends_on: f.depends_on, sections: [] };
      out.push(tab);
      section = null;
      continue;
    }
    if (!tab) {
      tab = { label: __("Details"), sections: [] };
      out.push(tab);
    }
    if (f.fieldtype === "Section Break") {
      startSection(f.label, f.depends_on);
      continue;
    }
    if (!section) startSection("");
    if (f.fieldtype === "Column Break") {
      // A column break starts the next column, so the fields that follow stack
      // under each other instead of continuing across the row.
      section.columns.push([]);
      continue;
    }
    section.columns[section.columns.length - 1].push(f);
  }
  return out;
});

// ---- depends_on / mandatory_depends_on evaluation ----
function evalDependsOn(expr: string | undefined): boolean {
  if (!expr) return true;
  let code = expr;
  if (code.startsWith("eval:")) code = code.slice(5);
  else return Boolean(values[code]);
  try {
    const fn = new Function("doc", `return (${code});`);
    return Boolean(fn(values));
  } catch {
    return true;
  }
}

function visibleFields(fields: any[]) {
  return fields.filter((f) => evalDependsOn(f.depends_on));
}

// Drop columns that `depends_on` has emptied, so a hidden column leaves no gap.
function visibleColumns(columns: any[][]) {
  return columns.map(visibleFields).filter((column) => column.length);
}

// A section whose every field is hidden must take its heading with it —
// otherwise a status-specific block leaves a bare title behind, e.g.
// "Reminders" on an application that was never an exception.
function visibleSections(sections: any[]) {
  return sections.filter(
    (section) =>
      evalDependsOn(section.depends_on) &&
      visibleColumns(section.columns).length
  );
}

function hasActionHistory(section: Section): boolean {
  return section.columns.some((column) =>
    column.some((field) => field.fieldname === "actions")
  );
}

// Account Closure's two tables are drawn as a card grid and a timeline. Both
// need the whole width: in the two-column section grid a lone column takes
// only the left half, which on a wide screen leaves the cards cramped beside
// a blank half. Other flows' tables are left as they were.
const FULL_WIDTH_TABLES = [
  "Account Closure Confirmation",
  "Account Closure Approval Log",
];
function spansFullWidth(section: Section): boolean {
  return (
    hasActionHistory(section) ||
    section.columns.some((column) =>
      column.some((field) => FULL_WIDTH_TABLES.includes(field.options))
    )
  );
}

// Likewise a tab with nothing left to show must drop its button, the way the
// Desk form does — an "Exception" tab on a rejected application opens onto an
// empty pane and reads like something failed to load.
const visibleTabs = computed<Tab[]>(() =>
  tabs.value.filter(
    (tab) =>
      evalDependsOn(tab.depends_on) && visibleSections(tab.sections).length
  )
);

// History is not built from fields, so it is appended to the field tabs
// rather than derived from them.
const tabButtons = computed(() => [
  ...visibleTabs.value.map((t) => ({ label: t.label, value: t.label })),
  { label: HISTORY_TAB, value: HISTORY_TAB },
]);

// Changing the status can hide the tab currently being viewed — switching an
// application from "Approved with Exception" to "Rejected" removes Exception
// under the agent. Fall back to the first tab that is still there, otherwise
// the pane goes blank with no tab selected.
watch(visibleTabs, (available) => {
  if (!available.length || activeTab.value === HISTORY_TAB) return;
  if (!available.some((tab) => tab.label === activeTab.value)) {
    activeTab.value = available[0].label;
  }
});

// Fetch on first open, and again on re-open so a change made in another tab
// is reflected rather than served from a stale first read.
watch(activeTab, (tab) => {
  if (tab === HISTORY_TAB) history.reload();
});

// Frappe resolves `fetch_from` on save, so a link change would otherwise leave
// the fetched name blank until the doc is written. Resolve it now, the way the
// Desk form does.
async function setValue(field: any, value: any) {
  values[field.fieldname] = value;
  if (fieldErrors[field.fieldname] && hasValue(value)) {
    delete fieldErrors[field.fieldname];
  }
  if (field.fieldname === "consideration" && form.value?.doctype === "Stock Transfer Request") {
    updateHodApproval();
  }
  if (form.value?.live_preview) {
    // Until the agent picks the closing desk it follows the demat answer.
    // Their pick is recorded in a flag the server reads; the value the
    // preview writes back is not a pick and never sets it.
    if (field.fieldname === "execution_desk" && value) {
      values.execution_desk_chosen = 1;
    }
    schedulePreview();
  }
  if (field.fieldtype !== "Link" || !form.value?.doctype) return;
  await applyFetched(field.fieldname, value);
  if (field.fieldname === "case_type") {
    enforceCaseTypeApprovals(form.value.doctype);
  }
  clearStaleDependents(field.fieldname);
}

// ---- live preview ----
// Some fields are worked out by the server from others: NIL Holding from the
// demat answer, whether Compliance or Management is needed from the account
// type, value and the settings, the document gate from the documents attached.
// Waiting for Save to show them leaves the form saying one thing while the
// answers beside it say another. So as a field changes the server is asked
// what a save would make of the values on screen, and the computed fields,
// the confirmation cards of a new case and the stage hints are updated from
// the reply. Nothing is saved.
const liveHints = ref<StageHint[] | null>(null);
let previewTimer: ReturnType<typeof setTimeout> | undefined;
let previewSeq = 0;

function schedulePreview() {
  clearTimeout(previewTimer);
  // Typing in a text box fires per keystroke; one request per pause is enough.
  previewTimer = setTimeout(() => runPreview(false), 300);
}

async function runPreview(initial: boolean) {
  const seq = ++previewSeq;
  let res: any;
  try {
    res = await call("philips_captial.api.preview_workflow_doc", {
      ticket: ticketId.value,
      values: { ...values },
    });
  } catch {
    // A preview that fails must never stop the agent working: Save and the
    // server's own checks are still the authority.
    return;
  }
  // An answer to an older edit would undo a newer one.
  if (seq !== previewSeq || !res) return;
  for (const [key, value] of Object.entries(res.values || {})) {
    values[key] = value;
  }
  if (res.hints) liveHints.value = res.hints;
  // Rows for a case that does not exist yet. An existing case's rows are the
  // server's and are never replaced here.
  if (res.confirmations && !form.value?.name) {
    const typed = new Map<string, any>(
      (values.confirmations || []).map((row: any) => [row.team, row])
    );
    values.confirmations = res.confirmations.map((row: any) => ({
      ...row,
      ...(typed.get(row.team) || {}),
      // The label and the status are the server's, whatever was typed.
      label: row.label,
      status: row.status,
    }));
    // The initial rows are the form's starting point, not an edit.
    if (initial) {
      pristine.value = JSON.parse(JSON.stringify({ ...pristine.value, ...values }));
    }
  }
}

function updateHodApproval() {
  // Match the controller: once requested, the HOD requirement is frozen.
  if (values.hod_requested_on) return;
  const original = form.value?.values || {};
  const amount = Number(values.consideration || 0);
  if (form.value?.name && amount === Number(original.consideration || 0)) {
    values.hod_required = Number(original.hod_required || 0);
    return;
  }
  const limit = Number(form.value?.workflow_config?.hod_limit || 0);
  values.hod_required = limit > 0 && amount >= limit ? 1 : 0;
}

function enforceCaseTypeApprovals(doctype: string) {
  if (doctype !== "Stock Transfer Request") return;
  for (const key of ["risk", "settlement"]) {
    if (Number(values[`case_type_${key}_required`])) {
      values[`${key}_required`] = 1;
    }
  }
}

// A link that restricts other links invalidates them when it changes: move an
// application to another branch and the Sub Broker, RM and Trader already on
// it are people from the branch it left. Leaving them would save a row the
// picker itself would no longer offer, and the agent has no reason to look at
// fields they are not editing.
//
// Branch is the restricting field here, and it is fetched from IB rather than
// typed — so changing IB has to clear them too. `applyFetched` runs first, so
// `values.branch` is the new branch by the time this is checked.
function clearStaleDependents(changed: string) {
  for (const df of form.value?.fields || []) {
    if (df.fieldtype !== "Link" || !df.link_filters || !values[df.fieldname]) {
      continue;
    }

    let parsed: any[];
    try {
      parsed =
        typeof df.link_filters === "string"
          ? JSON.parse(df.link_filters)
          : df.link_filters;
    } catch {
      continue;
    }
    if (!Array.isArray(parsed)) continue;

    const sources = parsed
      .map((row: any) =>
        Array.isArray(row) && typeof row[3] === "string"
          ? row[3].match(/^eval:doc\.([a-z0-9_]+)/i)?.[1]
          : null
      )
      .filter(Boolean) as string[];

    // Cleared either by editing the restricting field itself, or by editing
    // the field it is fetched from.
    const affected = sources.some(
      (s) => s === changed || fieldsByName.value[s]?.fetch_from?.startsWith(`${changed}.`)
    );
    if (affected) values[df.fieldname] = "";
  }
}

async function applyFetched(fieldname: string, value: any, seen = new Set<string>()) {
  if (seen.has(fieldname)) return;
  seen.add(fieldname);

  const fetched = await call("philips_captial.api.fetch_linked_values", {
    doctype: form.value.doctype,
    fieldname,
    value: value || "",
  });

  for (const [target, fetchedValue] of Object.entries(fetched || {})) {
    const df = fieldsByName.value[target];
    // Never overwrite something the agent set in an editable field.
    if (df && !df.read_only && values[target]) continue;
    values[target] = fetchedValue ?? "";

    // A fetched link (IB -> Branch) is itself a source for further fetches,
    // so Branch Name fills in too instead of staying blank until save.
    if (df?.fieldtype === "Link") {
      await applyFetched(target, values[target], seen);
    }
  }
}

const fieldsByName = computed<Record<string, any>>(() =>
  Object.fromEntries(
    (form.value?.fields || []).map((f: any) => [f.fieldname, f])
  )
);

function isRequired(field: any): boolean {
  if (field.reqd) return true;
  if (field.mandatory_depends_on) {
    return evalDependsOn(field.mandatory_depends_on);
  }
  return false;
}

function isDisabled(field: any): boolean {
  const f = form.value;
  if (!f?.perms?.write) return true;
  // `fetch_from` alone only supplies a default; the doctype says whether the
  // value may then be edited. Locking every fetched field would stop an agent
  // correcting one the source got wrong.
  if (field.read_only) return true;
  // `?? 0`, not a truthiness test: level 0 is a real permlevel. Treating it
  // as "no restriction" left level-0 fields enabled for a role that only
  // writes level 1 (CSS), and the server then dropped the edit silently —
  // the form reported "Saved" with the old value still in place.
  if (!(f.write_permlevels || []).includes(field.permlevel ?? 0)) {
    return true;
  }
  if (field.read_only_depends_on) {
    return evalDependsOn(field.read_only_depends_on);
  }
  return false;
}

// ---- save ----
const saveDoc = createResource({
  url: "philips_captial.api.save_workflow_doc",
  onSuccess(res: any) {
    toast.success(__("Saved"));
    clearFieldErrors();
    workflow.data = res;
    formMeta.reload();
    workflowActions.reload();
    // Saving here can change the ticket itself, not just this form: the status
    // is derived from this document, and reaching an outcome hands the ticket
    // to the next team, which reassigns it. Reloading only the ticket left the
    // assignee chip showing whoever held it before the hand-off until the page
    // was refreshed by hand. `reloadTicket` refetches the document, its
    // assignees and its activity feed together, which is what actually changed.
    refreshTicket?.();
  },
  onError(err: any) {
    // frappe-ui discards the server's message title while unwrapping
    // `_server_messages`, and consumes the response body, so the title has to
    // travel inside the HTML. Take the leading <h4> as the dialog heading.
    const body = (
      err?.messages?.length ? err.messages : [err?.message].filter(Boolean)
    ).join("");
    const heading = body.match(/^\s*<h4[^>]*>(.*?)<\/h4>/i);
    const title = heading ? heading[1].trim() : "";
    const html = heading ? body.slice(heading[0].length) : body;

    // Validation failures list fields that may sit on a tab the user cannot
    // see; a toast truncates them and offers no way to act. The server sends
    // formatted HTML, so render it rather than escaping it into `message`.
    if (html) {
      markInvalidFields(html);
      jumpToFirstMissingTab(html);
      $dialog({
        title: title || __("This change could not be saved"),
        html,
        size: "md",
        actions: [{ label: __("Got it"), variant: "solid" }],
      });
      return;
    }
    toast.error(__("Could not save. Please try again."));
  },
});

function save() {
  saveDoc.submit({ ticket: ticketId.value, values: { ...values } });
}

function hasValue(value: any): boolean {
  if (Array.isArray(value)) return value.length > 0;
  return value !== undefined && value !== null && String(value).trim() !== "";
}

function clearFieldErrors() {
  Object.keys(fieldErrors).forEach((k) => delete fieldErrors[k]);
}

// The server tags each missing field with its fieldname (`data-field`), so
// the exact controls can be outlined instead of only listed in the dialog.
function markInvalidFields(html: string, useMessages = false) {
  clearFieldErrors();
  const items = new DOMParser()
    .parseFromString(html, "text/html")
    .querySelectorAll<HTMLElement>("[data-field]");
  let first: string | undefined;
  items.forEach((item) => {
    const name = item.dataset.field as string;
    first ??= name;
    // A refused save lists bare labels, so the message is generic; a refused
    // action gives the reason in the list item, which is shown under the field.
    fieldErrors[name] = useMessages
      ? (item.textContent || "").trim()
      : __("This field is required");
  });
  const tab = first && tabOfField(first);
  if (tab) activeTab.value = tab;
}

// The tab a field sits on, so a refusal can open it.
function tabOfField(fieldname: string): string | undefined {
  return tabs.value.find((t) =>
    t.sections.some((s) =>
      s.columns.some((column) => column.some((f) => f.fieldname === fieldname))
    )
  )?.label;
}

// The server names the tab each missing field belongs to; open the first one
// so the user lands where the work is.
function jumpToFirstMissingTab(html: string) {
  const match = html.match(/<b>(.+?) tab<\/b>/);
  if (!match) return;
  const label = match[1].trim();
  const target = tabs.value.find((t) => t.label === label);
  if (target) activeTab.value = target.label;
}

watch(ticketId, () => {
  clearFieldErrors();
  workflow.reload();
  formMeta.reload();
  workflowActions.reload();
});
</script>
