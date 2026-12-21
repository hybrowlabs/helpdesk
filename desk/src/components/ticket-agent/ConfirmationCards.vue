<template>
  <!-- One card per team, laid out as a grid that fills the width it is given.
       A card shows only what the person looking at it can use: the boxes they
       may fill in, and the record of what already happened. A row's request
       and decision stamps, an empty remarks box on a decided row, and the
       forwarding-mail line once the mail has gone are left out, because none
       of them is something to read or fill in at that point. -->
  <div class="grid grid-cols-[repeat(auto-fill,minmax(20rem,1fr))] gap-3">
    <div
      v-for="(row, index) in rows"
      :key="row.name || row.team || index"
      class="flex flex-col gap-2.5 rounded-lg border p-3"
      :class="cardClass(row)"
    >
      <div class="flex items-center justify-between gap-2">
        <span class="text-base font-semibold text-ink-gray-8">
          {{ row.team }}
        </span>
        <Badge
          :label="__(row.status || 'Not Asked')"
          :theme="statusTheme(row.status)"
          variant="subtle"
        />
      </div>
      <p v-if="row.label" class="text-sm text-ink-gray-6">{{ row.label }}</p>

      <!-- CSS, before the case is sent -->
      <FormControl
        v-if="canEdit(row, 'required')"
        type="checkbox"
        :label="__('This team has to confirm')"
        :modelValue="isRequired(row)"
        @update:modelValue="(v: boolean) => update(index, 'required', v ? 1 : 0)"
      />
      <div
        v-if="canEdit(row, 'not_required_reason') && !isRequired(row)"
        class="flex flex-col gap-1"
      >
        <FormLabel :label="__('Why is it not required?')" :required="true" />
        <FormControl
          type="textarea"
          :rows="2"
          :modelValue="row.not_required_reason"
          @update:modelValue="(v: string) => update(index, 'not_required_reason', v)"
        />
      </div>
      <p
        v-else-if="!isRequired(row) && row.not_required_reason"
        class="text-sm text-ink-gray-6"
      >
        {{ __("Not required: {0}", [row.not_required_reason]) }}
      </p>
      <div
        v-if="canEdit(row, 'note') && isRequired(row)"
        class="flex flex-col gap-1"
      >
        <FormLabel :label="__('Line in the forwarding email')" />
        <FormControl
          type="textarea"
          :rows="2"
          :modelValue="row.note"
          @update:modelValue="(v: string) => update(index, 'note', v)"
        />
      </div>

      <!-- The team whose turn it is -->
      <div v-if="canEdit(row, 'remarks')" class="flex flex-col gap-1">
        <FormLabel
          :label="__('Your remarks')"
          :required="Boolean(Number(row.remarks_required))"
        />
        <FormControl
          type="textarea"
          :rows="3"
          :placeholder="
            Number(row.remarks_required)
              ? __('Needed to approve or reject')
              : __('Needed to reject, optional to approve')
          "
          :modelValue="row.remarks"
          @update:modelValue="(v: string) => update(index, 'remarks', v)"
        />
        <p class="text-xs text-ink-gray-6">
          {{
            __("Save, then choose Approve {0} or Reject {0} above.", [row.team])
          }}
        </p>
      </div>

      <!-- What the team said, once it is on record -->
      <div v-else-if="reasonText(row)" class="flex flex-col gap-0.5">
        <span class="text-xs font-medium text-ink-gray-5">
          {{ row.status === "Rejected" ? __("Rejected because") : __("Remarks") }}
        </span>
        <p
          class="whitespace-pre-wrap text-sm"
          :class="row.status === 'Rejected' ? 'text-ink-red-6' : 'text-ink-gray-8'"
        >
          {{ reasonText(row) }}
        </p>
      </div>

      <div
        v-if="row.requested_on || row.decided_on"
        class="mt-auto flex flex-col gap-0.5 border-t pt-2 text-xs text-ink-gray-5"
      >
        <span v-if="row.requested_on">
          {{ __("Asked") }}
          {{ stamp(row.requested_on) }}<template v-if="row.requested_by">
            · {{ person(row.requested_by) }}</template
          >
        </span>
        <span v-if="row.decided_on">
          {{ __("Decided") }}
          {{ stamp(row.decided_on) }}<template v-if="row.decided_by">
            · {{ person(row.decided_by) }}</template
          >
        </span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { __ } from "@/translation.ts";
import { useUserStore } from "@/stores/user";
import { Badge, FormControl, FormLabel, dayjs } from "frappe-ui";
import { computed } from "vue";

const props = defineProps<{
  modelValue: Record<string, any>[] | undefined;
  // False when the whole table is locked for this user.
  disabled?: boolean;
  // Which cells of which saved row the signed-in user may change, by row name.
  // The server decides this; the card only follows it.
  editableByRow?: Record<string, string[]>;
}>();

const emit = defineEmits<{ "update:modelValue": [value: any] }>();

const userStore = useUserStore();
const rows = computed(() => props.modelValue || []);

// A row the case has not saved yet is only ever CSS's to set up. Its status,
// remarks and stamps are the flow's, whatever the form is holding.
const NEW_ROW_FIELDS = ["required", "note", "not_required_reason"];

function canEdit(row: Record<string, any>, fieldname: string): boolean {
  if (props.disabled) return false;
  if (!row.name && row.team === "DP") return fieldname === "note";
  if (!row.name) return NEW_ROW_FIELDS.includes(fieldname);
  return !!props.editableByRow?.[row.name]?.includes(fieldname);
}

function isRequired(row: Record<string, any>): boolean {
  return Boolean(Number(row.required ?? 1));
}

function update(index: number, fieldname: string, value: any) {
  emit(
    "update:modelValue",
    rows.value.map((row, i) => (i === index ? { ...row, [fieldname]: value } : row))
  );
}

function reasonText(row: Record<string, any>): string {
  const text =
    row.status === "Rejected"
      ? row.rejection_reason || row.remarks
      : row.remarks;
  return String(text || "").trim();
}

function statusTheme(status: string | undefined) {
  if (status === "Approved") return "green";
  if (status === "Rejected") return "red";
  if (status === "Pending") return "orange";
  return "gray";
}

function cardClass(row: Record<string, any>) {
  if (row.status === "Rejected") return "border-outline-red-1 bg-surface-red-1";
  // It is this user's turn: lift the card so it is the one they look at.
  if (canEdit(row, "remarks")) return "border-outline-amber-1 bg-surface-amber-1";
  return "border-outline-gray-2 bg-surface-gray-1";
}

function stamp(value: string) {
  return dayjs(value).format("DD MMM, hh:mm a");
}

function person(email: string) {
  return userStore.getUser(email)?.full_name || email;
}
</script>
