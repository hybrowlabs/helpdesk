<template>
  <div class="flex flex-1 flex-col overflow-y-auto px-5 py-4">
    <div v-if="workflow.loading" class="flex items-center justify-center py-8">
      <Button :loading="true" variant="ghost" size="lg" />
    </div>
    <template v-else-if="data?.workflow">
      <!-- Header -->
      <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div class="flex min-w-0 flex-wrap items-center gap-2">
          <span class="text-lg font-semibold text-ink-gray-8">
            {{ data.workflow.name || __(data.workflow.doctype) }}
          </span>
          <Badge
            v-if="data.workflow.status"
            :label="data.workflow.status.label"
            :theme="data.workflow.status.color"
            variant="subtle"
          />
          <div v-if="progressTab && !formMeta.loading" class="flex min-w-0 flex-wrap items-center gap-2 text-sm" aria-live="polite">
            <span class="text-ink-gray-5">{{ stageAssignees.length ? __('Assigned to') : __('Unassigned') }}</span>
            <span v-for="user in stageAssignees" :key="user" :title="user" class="flex min-w-0 items-center gap-1.5 text-ink-gray-8">
              <UserAvatar :name="user" size="xs" />
              <span class="break-words font-medium">{{ users.getUser(user)?.full_name || user }}</span>
            </span>
          </div>
          <Badge
            v-for="badge in workflowBadges"
            :key="badge.fieldname"
            :label="badge.label"
            :theme="badge.theme || 'orange'"
            variant="subtle"
          />
        </div>
        <div class="flex min-w-0 flex-wrap items-center gap-2">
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
            :disabled="isDirty || saveDoc.loading || applyAction.loading || releaseBlocked(transition)"
            :loading="applyAction.loading"
            @click="onAction(transition)"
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

      <Dialog
        v-model:open="showExecutionDialog"
        :title="__(executionAction)"
        :actions="[{ label: __(executionAction), variant: 'solid', loading: applyAction.loading, onClick: submitExecution }]"
      >
        <p class="text-sm text-ink-gray-7">{{ __('Confirm this execution action?') }}</p>
      </Dialog>

      <Dialog
        v-model:open="showRejectDialog"
        :title="__('Rejection email')"
        size="3xl"
      >
        <div class="flex flex-col gap-4 text-base text-ink-gray-8">
          <div class="flex items-center justify-between gap-2">
            <span class="text-sm text-ink-gray-6">{{ __('Select a contact or type an email and press Enter.') }}</span>
            <Button variant="ghost" :label="__('Restore defaults')" @click="resetRecipients" />
          </div>
          <div :key="recipientVersion" class="divide-y divide-outline-gray-2 rounded-lg border border-outline-gray-2">
            <div class="flex items-start gap-2 p-3" role="group" :aria-label="__('To')">
              <span class="w-12 shrink-0 pt-1.5 font-medium">{{ __('To') }} <span class="text-ink-red-3">*</span></span>
              <EmailMultiSelect
                ref="toPicker" v-model="rejectionTo" class="min-w-0 flex-1"
                :existing-users="rejectionCc" :validate="validateEmailWithZod"
                fixed-search allow-custom-email :custom-email-label="__('Add recipient')"
                :placeholder="__('Add recipient')"
              />
            </div>
            <div class="flex items-start gap-2 p-3" role="group" :aria-label="__('Cc')">
              <span class="w-12 shrink-0 pt-1.5 font-medium">{{ __('Cc') }}</span>
              <EmailMultiSelect
                ref="ccPicker" v-model="rejectionCc" class="min-w-0 flex-1"
                :existing-users="rejectionTo" :validate="validateEmailWithZod"
                fixed-search allow-custom-email :custom-email-label="__('Add recipient')"
                :placeholder="__('Add Cc (optional)')"
              />
            </div>
            <div class="flex gap-2 px-3 py-3 text-ink-gray-6">
              <span class="w-12 shrink-0">{{ __('Subject') }}</span>
              <span class="truncate">Re: {{ ticket?.doc?.subject }}</span>
            </div>
          </div>
          <label class="flex flex-col gap-2">
            <span class="font-medium">{{ __('Message') }} <span class="text-ink-red-3">*</span></span>
            <textarea
              v-model="rejectionMessage" rows="10"
              class="min-h-36 w-full resize-y rounded-lg border-outline-gray-2 bg-surface-base p-3 text-base leading-6 focus:border-outline-gray-5 focus:ring-0"
              :placeholder="__('Explain why the case is being rejected and what the client can do next.')"
            />
          </label>
          <p class="text-sm text-ink-gray-6">{{ __('Sending this email rejects the case and saves the message as the rejection reason.') }}</p>
          <ErrorMessage :message="rejectionError" />
        </div>
        <template #actions>
          <div class="flex justify-end gap-2">
            <Button :label="__('Cancel')" :disabled="rejectCase.loading" @click="showRejectDialog = false" />
            <Button theme="red" variant="solid" :label="__('Send and reject')" :loading="rejectCase.loading" @click="sendRejection" />
          </div>
        </template>
      </Dialog>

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
          :options="tabButtons"
          v-model="activeTab"
        />
        <template v-for="tab in visibleTabs" :key="tab.label">
          <div
            v-show="tab.label === activeTab"
            :class="tab.cards ? 'approvals-container' : 'flex flex-col gap-5'"
          >
            <ClosureExecutionCards v-if="tab.execution" :doc="values" :requires-dp="requiresDP" :stage-labels="stageLabels">
              <template #remarks>
                <div v-if="sortedActions.some(action => action.execution_remarks)" class="mt-3">
                  <FormControl
                    v-model="executionRemarks"
                    type="textarea"
                    :rows="3"
                    :disabled="applyAction.loading"
                    :label="__('Remarks (optional)')"
                    :placeholder="__('Add a note for this step')"
                  />
                  <p class="mt-1 text-xs text-ink-gray-6">{{ __('Remarks are saved when you confirm the action.') }}</p>
                </div>
              </template>
            </ClosureExecutionCards>
            <div :class="tab.cards ? 'approvals-layout' : 'contents'">
            <div v-for="(group, gi) in sectionGroups(tab)" :key="gi" :class="group.cls">
            <div
              v-for="(section, si) in group.sections"
              :key="si"
              class="flex min-w-0 flex-col gap-3"
              :class="tab.cards ? approvalCardClass(section) : ''"
              :data-last="tab.cards && section.statusKey ? isLastApproval(section) : undefined"
              :data-state="tab.cards && section.statusKey ? approvalTheme(section) : undefined"
              :data-skipped="tab.cards && section.statusKey ? approvalStatus(section) === 'Skipped' : undefined"
            >
              <span v-if="tab.cards && section.statusKey" class="approval-number" aria-hidden="true">
                {{ approvalStatus(section) === 'Skipped' ? '–' : approvalStep(section) }}
              </span>
              <div
                v-if="section.label || tab.cards"
                :class="tab.cards ? 'flex items-center justify-between gap-2 text-base font-semibold text-ink-gray-8' : 'text-sm font-medium text-ink-gray-6 border-b pb-1'"
              >
                {{ section.label || __('Closure details') }}
                <Badge v-if="section.statusKey" :label="__(approvalStatus(section))" :theme="approvalTheme(section)" variant="subtle" />
              </div>
              <p v-if="section.statusKey && !evalDependsOn(section.depends_on)" class="text-sm text-ink-gray-6">
                {{ approvalSummary(section) }}
              </p>
              <div
                v-else
                class="grid gap-x-6 gap-y-3 items-start"
                :class="tab.cards || spansFullWidth(section) ? 'grid-cols-1' : 'grid-cols-2'"
              >
                <div
                  v-for="(column, ci) in visibleColumns(section.columns)"
                  :key="ci"
                  class="flex flex-col gap-3"
                >
                  <template v-for="field in column" :key="field.fieldname">
                    <div v-if="isDisplayValue(field)" class="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
                      <span class="text-ink-gray-5">{{ field.label }}<span v-if="documentFields.includes(field.fieldname)" class="text-ink-red-3"> *</span></span>
                      <span class="min-w-0 whitespace-pre-wrap break-words font-medium text-ink-gray-8">{{ displayValue(field) }}</span>
                    </div>
                    <FieldControl
                      v-else
                      :field="field"
                      :modelValue="values[field.fieldname]"
                      :doc="values"
                      :fields="form?.fields || []"
                      :disabled="isDisabled(field)"
                      :required="isRequired(field)"
                      :releaseRequired="documentFields.includes(field.fieldname)"
                      :error="fieldErrors[field.fieldname]"
                      :rowEditable="form?.row_editable?.[field.fieldname]"
                      :rowEditableByRow="form?.row_editable_by_row?.[field.fieldname]"
                      :columnValues="form?.link_values?.[field.fieldname]"
                      :fixedRows="(form?.fixed_rows || []).includes(field.fieldname)"
                      :missingRequired="field.fieldname === 'actions' ? form?.missing_required : undefined"
                      @update:modelValue="(v) => setValue(field, v)"
                    />
                    <p
                      v-if="field.fieldname === 'reason_for_closure' && reasonAuthor"
                      class="-mt-1 break-words text-sm text-ink-gray-6"
                      :title="reasonAuthor"
                    >
                      {{ __('Reason entered by: {0}', [users.getUser(reasonAuthor)?.full_name || reasonAuthor]) }}
                    </p>
                  </template>
                </div>
              </div>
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
import EmailMultiSelect from "@/components/EmailMultiSelect.vue";
import { validateEmailWithZod } from "@/utils";
import ClosureExecutionCards from "@/components/ticket-agent/ClosureExecutionCards.vue";
import { useUserStore } from "@/stores/user";
import UserAvatar from "@/components/UserAvatar.vue";
import { globalStore } from "@/stores/globalStore";
import {
  Badge,
  Button,
  Dialog,
  ErrorMessage,
  FormControl,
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
const workflowBadges = computed(() => {
  const badges = data.value?.workflow?.badges || [];
  if (!("nil_holding" in values)) return badges;
  const label = form.value?.fields?.find((field) => field.fieldname === "nil_holding")?.label || __("NIL Holding");
  return Number(values.nil_holding)
    ? [{ fieldname: "nil_holding", label, theme: "orange" }]
    : badges.filter((badge) => badge.fieldname !== "nil_holding");
});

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
    inheritedDocuments.clear();
    if (res.doctype === "Account Closure Request" && !res.name) {
      for (const key of closureDocuments) if (values[key]) inheritedDocuments.add(key);
    }
    enforceCaseTypeApprovals(res.doctype);
    clearTimeout(previewTimer);
    previewSeq++;
    requiresDP.value = !!res.workflow_config?.requires_dp;
    documentFields.value = res.workflow_config?.required_document_fields || [];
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
  execution_remarks?: boolean;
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

// The final rejection is a letter, not just a status. CSS writes it here and
// it goes to the client, with the RM, CSS and the IB copied, as the case is
// rejected. A team sending the case back is a different action and stays a
// plain button.
const showRejectDialog = ref(false);
const rejectionMessage = ref("");
const rejectionTo = ref<string[]>([]);
const rejectionCc = ref<string[]>([]);
const rejectionError = ref("");
const toPicker = ref<InstanceType<typeof EmailMultiSelect>>();
const ccPicker = ref<InstanceType<typeof EmailMultiSelect>>();
const recipientVersion = ref(0);

function resetRecipients() {
  const defaults = form.value?.workflow_config?.rejection_recipients;
  rejectionTo.value = [...(defaults?.to || [])];
  rejectionCc.value = [...(defaults?.cc || [])];
  recipientVersion.value++;
  rejectionError.value = "";
}

// Both DP gates use saved values. Other teams and Reject DP remain available.
function releaseBlocked(transition: WorkflowTransition): boolean {
  return ["Release Hold", "Approve DP"].includes(transition.action) &&
    form.value?.doctype === "Account Closure Request" &&
    (formMeta.loading || !!form.value.workflow_config?.missing_document_fields?.length);
}

const showExecutionDialog = ref(false);
const executionAction = ref("");
const executionRemarks = ref("");

watch([ticketId, () => values.status], () => {
  executionRemarks.value = "";
  showExecutionDialog.value = false;
});

function submitExecution() {
  if (applyAction.loading || !showExecutionDialog.value) return;
  applyAction.submit({
    ticket: ticketId.value,
    action: executionAction.value,
    remarks: executionRemarks.value.trim(),
  });
}

function onAction(transition: WorkflowTransition) {
  if (releaseBlocked(transition)) return;
  if (transition.execution_remarks) {
    executionAction.value = transition.action;
    showExecutionDialog.value = true;
    return;
  }
  if (transition.action !== "Reject Case") {
    applyAction.submit({ ticket: ticketId.value, action: transition.action });
    return;
  }
  resetRecipients();
  rejectionMessage.value = String(values.rejection_reason || "").trim();
  showRejectDialog.value = true;
}

function sendRejection() {
  if (rejectCase.loading) return;
  if (toPicker.value?.hasPendingInput() || ccPicker.value?.hasPendingInput()) {
    rejectionError.value = __("Press Enter to add the address or clear the search before sending.");
    return;
  }
  const message = rejectionMessage.value.trim();
  if (!message) {
    rejectionError.value = __("Write the rejection email before rejecting the case.");
    return;
  }
  if (!rejectionTo.value.length) {
    rejectionError.value = __("Add at least one To recipient.");
    return;
  }
  rejectionError.value = "";
  rejectCase.submit({
    ticket: ticketId.value,
    message,
    to: JSON.stringify(rejectionTo.value),
    cc: JSON.stringify(rejectionCc.value),
  });
}

const rejectCase = createResource({
  url: "philips_captial.api.reject_closure_case",
  onSuccess() {
    showRejectDialog.value = false;
    toast.success(__("Rejection email sent and the case rejected"));
    clearFieldErrors();
    workflow.reload();
    formMeta.reload();
    workflowActions.reload();
    if (history.data) history.reload();
    refreshTicket?.();
  },
  onError(error: any) {
    toast.error((error?.messages || [error?.message || __("The rejection email could not be sent")]).join(" "));
  },
});

const applyAction = createResource({
  url: "philips_captial.api.apply_workflow_action",
  onSuccess() {
    showExecutionDialog.value = false;
    executionRemarks.value = "";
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
  statusKey?: string;
  depends_on?: string;
  columns: any[][];
}
interface Tab {
  label: string;
  fieldname?: string;
  cards?: boolean;
  execution?: boolean;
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
      const closure = form.value?.doctype === "Account Closure Request";
      tab = {
        label: f.label, fieldname: f.fieldname, depends_on: f.depends_on, sections: [],
        cards: closure && f.fieldname === "approvals_tab",
        execution: closure && f.fieldname === "execution_tab",
      };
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
    if (tab.cards && f.fieldname.endsWith("_status")) {
      section!.statusKey = f.fieldname;
    }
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

const users = useUserStore();
const reasonAuthor = computed(() =>
  values.reason_for_closure && values.reason_for_closure === pristine.value.reason_for_closure
    ? form.value?.workflow_config?.reason_entered_by
    : null
);
// Compact audit text belongs only to the approval cards. Other tabs use the original controls.
const approvalFields = computed(() => new Set(
  tabs.value.find(tab => tab.cards)?.sections.flatMap(section => section.columns.flat())
));

function isDisplayValue(field: any) {
  if (!approvalFields.value.has(field) || field.fieldtype === "Table") return false;
  return field.read_only || (isDisabled(field) && (field.fetch_from || field.fieldname.endsWith("_remarks") || field.fieldname === "reason_for_closure"));
}

// The summary card lists all of these even when blank, so agents see what is missing.
const closureDetailFields = ["reason_for_closure"];
// Derived routing flags are already reflected by the Compliance and Management cards.
const hiddenApprovalFields = ["compliance_required", "compliance_reason", "management_required"];

function displayValue(field: any) {
  const value = values[field.fieldname];
  if (closureDetailFields.includes(field.fieldname) && !hasValue(value) && field.fieldtype !== "Check") return __("Not provided");
  if (field.fieldtype === "Check") return Number(value) ? __("Yes") : __("No");
  if (field.fieldtype === "Datetime") return dayjs(value).format("DD MMM YYYY, hh:mm a");
  if (field.options === "User") return users.getUser(value)?.full_name || value;
  return value;
}

function visibleFields(fields: any[]) {
  return fields.filter((f) => {
    if (form.value?.doctype === "Account Closure Request" && approvalFields.value.has(f)) {
      if (hiddenApprovalFields.includes(f.fieldname)) return false;
      if (closureDetailFields.includes(f.fieldname)) return true;
    }
    if (!evalDependsOn(f.depends_on)) return false;
    if (form.value?.doctype !== "Account Closure Request") return true;
    const key = f.fieldname;
    if (["closed_by", "closed_on"].includes(key)) return false;
    if (key === "rejection_reason" && !hasValue(values[key])) return false;
    if (key === "management_status" && isDisabled(f)) return false;
    // Read-only decision states are already shown in the card header.
    if (["rm_status", "hod_status", "compliance_status"].includes(key)) return false;
    if (key === "management_response_mail" && isDisabled(f) && !values[key]) return false;
    if (key === "management_response_note" && isDisabled(f) && !values[key]) return false;
    return !isDisplayValue(f) || hasValue(values[key]) || documentFields.value.includes(key);
  });
}

// Drop columns that `depends_on` has emptied, so a hidden column leaves no gap.
function visibleColumns(columns: any[][]) {
  return columns.map(visibleFields).filter((column) => column.length);
}

// Approval cards keep their status header even before their inputs become visible.
function visibleSections(sections: Section[]) {
  return sections.filter(section => section.statusKey ||
    (evalDependsOn(section.depends_on) && visibleColumns(section.columns).length)
  );
}

// Approvals show the closure summary beside the timeline when the pane has room.
function sectionGroups(tab: Tab) {
  const sections = visibleSections(tab.sections);
  if (!tab.cards) return [{ cls: "contents", sections }];
  return [
    { cls: "approvals-aside", sections: sections.filter(section => !section.statusKey) },
    { cls: "approvals-main", sections: sections.filter(section => section.statusKey) },
  ].filter(group => group.sections.length);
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
      evalDependsOn(tab.depends_on) && (tab.execution || visibleSections(tab.sections).length)
  )
);

const stageAssignees = computed<string[]>(() => form.value?.workflow_config?.stage_assignees || []);
// Execution stage names the desk set on Account Closure Settings; display only.
const stageLabels = computed<Record<string, string>>(() => form.value?.workflow_config?.stage_labels || {});
// The active workflow stage stays marked even when the agent reads a different tab.
const progressTab = computed(() => {
  if (form.value?.doctype !== "Account Closure Request" || !form.value.name) return;
  const stage = values.status;
  if (["CSS Entry", "Returned to CSS"].includes(stage)) return "request_tab";
  if (stage === "On Hold") return "holdings_tab";
  if (stage === "Confirmations Pending") return "confirmations_tab";
  if (["RM Pending", "HOD Pending", "Compliance Pending", "Awaiting Management"].includes(stage)) return "approvals_tab";
  if (["DP Execution", "ISIN Activation Hold", "CSS Execution", "Payments Execution",
    "CSS Final Review", "Account Opening Execution"].includes(stage)) return "execution_tab";
});

const tabButtons = computed(() => [
  ...visibleTabs.value.map((t) => ({
    label: t.label, value: t.label,
    ...(progressTab.value && t.fieldname === progressTab.value
      ? { class: "closure-in-progress", tooltip: __("In progress: {0}", [values.status]) }
      : {}),
  })),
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
  if (isNewClosureEntry()) {
    inheritedDocuments.delete(field.fieldname);
    if ((field.fieldname === "customer" && value !== values.customer) ||
        (field.fieldname === "demat_account" && value !== "Yes")) {
      for (const key of inheritedDocuments) values[key] = "";
      inheritedDocuments.clear();
    }
  }
  if (form.value?.doctype === "Account Closure Request" && field.fieldname === "demat_account" && values.demat_account !== value) {
    values.nil_holding = value === "No" ? 1 : 0;
  }
  values[field.fieldname] = value;
  if (fieldErrors[field.fieldname] && hasValue(value)) {
    delete fieldErrors[field.fieldname];
  }
  if (field.fieldname === "consideration" && form.value?.doctype === "Stock Transfer Request") {
    updateHodApproval();
  }
  if (form.value?.live_preview) schedulePreview();
  if (field.fieldname === "demat_account" && value === "Yes" && isNewClosureEntry()) {
    await fillMissingDematFields();
    return;
  }
  if (field.fieldtype !== "Link" || !form.value?.doctype) return;
  await applyFetched(field.fieldname, value);
  // Customer autofill may supply the Demat answer after the first preview.
  if (form.value?.live_preview && field.fieldname === "customer") schedulePreview();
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
const documentFields = ref<string[]>([]);
const requiresDP = ref(false);
let previewTimer: ReturnType<typeof setTimeout> | undefined;
let previewSeq = 0;

function schedulePreview() {
  previewSeq++;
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
  requiresDP.value = !!res.requires_dp;
  documentFields.value = res.required_document_fields || [];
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

  if (fieldname === "customer" && values.customer !== value) return;
  for (const [target, fetchedValue] of Object.entries(fetched || {})) {
    // Never import another client's files into an existing closure.
    if (form.value?.doctype === "Account Closure Request" && fieldname === "customer") {
      if (values.customer !== value) return;
      if (closureDocuments.includes(target)) {
        if (isNewClosureEntry() && (values.demat_account || fetched.demat_account) === "Yes") {
          fillClientDefault(target, fetchedValue);
        }
        continue;
      }
      if (dematFields.includes(target) && !isNewClosureEntry()) continue;
    }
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

const dematFields = ["demat_account", "depository", "account_mode", "dp_id", "dp_name", "demat_client_id"];
const closureDocuments = ["dis_reference", "dis_slip", "closure_form", "target_dp_cmr", "target_dp", "target_client"];
const inheritedDocuments = new Set<string>();

function fillClientDefault(key: string, value: unknown) {
  if (values[key] || !value) return;
  values[key] = value;
  if (closureDocuments.includes(key)) inheritedDocuments.add(key);
}

function isNewClosureEntry() {
  return form.value?.doctype === "Account Closure Request" && !form.value.name && values.status === "CSS Entry";
}

async function fillMissingDematFields() {
  const customer = values.customer;
  const keys = [...dematFields, ...closureDocuments];
  if (!customer || keys.every(key => values[key])) return;
  try {
    const client = await call("philips_captial.api.fetch_linked_values", {
      doctype: "Account Closure Request", fieldname: "customer", value: customer,
    });
    if (!isNewClosureEntry() || values.customer !== customer || values.demat_account !== "Yes") return;
    for (const key of keys) fillClientDefault(key, client[key]);
    schedulePreview();
  } catch {
    toast.error(__("Could not fetch Demat fields from the client."));
  }
}

function approvalStatus(section: Section): string {
  const key = section.statusKey || "";
  const status = values[key];
  if (status && !["Not Asked", "Not Required"].includes(status)) return status;
  if (key === "compliance_status" && !Number(values.compliance_required)) return "Skipped";
  return values.status === "Rejected" ? "Not started" : "Upcoming";
}

function approvalSummary(section: Section): string {
  const status = approvalStatus(section);
  if (status === "Skipped") return __("Skipped: no Compliance rule applies to this case.");
  if (status === "Not started") return __("The case was rejected before this review.");
  switch (section.statusKey) {
    case "rm_status": return __("Starts after all required teams confirm.");
    case "hod_status": return __("Starts after RM approval.");
    case "compliance_status": return __("Starts after HOD approval.");
    default: return Number(values.compliance_required)
      ? __("Starts after Compliance approval.") : __("Starts after HOD approval.");
  }
}

// Number the approval stages in order; the closure details card is not a stage.
function approvalSections(): Section[] {
  return visibleSections(tabs.value.find(tab => tab.cards)?.sections || []).filter(section => section.statusKey);
}
function approvalStep(section: Section): number {
  return approvalSections().indexOf(section) + 1;
}
function isLastApproval(section: Section): boolean {
  const sections = approvalSections();
  return sections[sections.length - 1] === section;
}

function approvalTheme(section: Section) {
  const status = approvalStatus(section);
  if (status === "Approved") return "green";
  if (status === "Rejected") return "red";
  if (status === "Pending" || status === "Awaiting Reply") return "orange";
  return "gray";
}

function approvalCardClass(section: Section) {
  const base = "rounded-lg border p-3 " + (section.statusKey ? "approval-step " : "");
  if (!section.statusKey) return base + "border-outline-gray-2 bg-surface-gray-1";
  const theme = approvalTheme(section);
  if (theme === "red") return base + "border-outline-red-1 bg-surface-red-1";
  if (theme === "orange") return base + "border-outline-amber-1 bg-surface-amber-1";
  return base + "border-outline-gray-2 bg-surface-gray-1";
}

function isRequired(field: any): boolean {
  if (field.fieldname === "reason_for_closure" && values.status === "RM Pending") return true;
  if (field.reqd) return true;
  if (field.mandatory_depends_on) {
    return evalDependsOn(field.mandatory_depends_on);
  }
  return false;
}

function isDisabled(field: any): boolean {
  const f = form.value;
  if (!f?.perms?.write) return true;
  const editable = f.workflow_config?.editable_fields;
  if (editable && !editable.includes(field.fieldname)) return true;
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

<style scoped>
:deep(.closure-in-progress) {
  position: relative;
  box-shadow: inset 0 -3px #d97706;
}
:deep(.closure-in-progress > :first-child) {
  color: #92400e;
  background: #fef3c7;
  font-weight: 600;
}
:deep(.closure-in-progress > :first-child::before) {
  content: '';
  width: 0.45rem;
  height: 0.45rem;
  flex-shrink: 0;
  border-radius: 50%;
  background: #d97706;
}
:deep(.closure-in-progress[data-state='checked']) {
  outline: 2px solid #d97706;
  outline-offset: -2px;
}

/* Size from the ticket pane, not the browser window behind its side panels. */
.approvals-container {
  container-type: inline-size;
}
.approvals-layout,
.approvals-main {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.approvals-layout {
  max-width: 72rem;
}
.approvals-aside {
  min-width: 0;
}
@container (min-width: 52rem) {
  .approvals-layout {
    flex-direction: row-reverse;
    align-items: flex-start;
    gap: 1.5rem;
  }
  .approvals-main {
    flex: 1 1 0;
    min-width: 0;
  }
  .approvals-aside {
    flex: 0 0 20rem;
    position: sticky;
    top: 0;
  }
}

/* Approval stages share the execution timeline's rail. */
.approval-step {
  position: relative;
  margin-left: 3rem;
}
.approval-number {
  position: absolute;
  left: -3rem;
  top: 0.5rem;
  z-index: 1;
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border-radius: 50%;
  font-weight: 600;
  color: #334155;
  background: #e2e8f0;
}
.approval-step:not([data-last='true'])::after {
  content: '';
  position: absolute;
  left: calc(-2rem - 1px);
  top: 2.5rem;
  bottom: -1.25rem;
  width: 2px;
  background: #94a3b8;
}
.approval-step[data-state='green'] > .approval-number,
.approval-step[data-state='green']:not([data-last='true'])::after {
  color: white;
  background: #047857;
}
.approval-step[data-state='orange'] > .approval-number {
  color: #422006;
  background: #fbbf24;
}
.approval-step[data-state='red'] > .approval-number {
  color: white;
  background: #dc2626;
}
.approval-step[data-skipped='true'] {
  opacity: 0.8;
}
.approval-step[data-skipped='true'] > .approval-number {
  background: white;
  border: 2px dashed #94a3b8;
}
</style>
