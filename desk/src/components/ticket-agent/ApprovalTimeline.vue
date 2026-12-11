<template>
  <!-- The decisions on a case, oldest first, as a timeline. Every row is
       read-only: the flow appends them and nothing here edits one. One line
       says what was decided and by whom, and the remarks sit under it, so a
       long history reads down the page instead of as a wide table. -->
  <div
    v-if="!rows.length"
    class="rounded-lg border border-dashed border-outline-gray-2 px-4 py-6 text-center text-sm text-ink-gray-5"
  >
    {{ __("No decisions have been recorded yet.") }}
  </div>
  <ol v-else class="flex max-w-3xl flex-col">
    <li
      v-for="(row, index) in rows"
      :key="row.name || index"
      class="relative flex gap-3 pb-5 last:pb-0"
    >
      <!-- The line joins one dot to the next; the last entry has none. -->
      <span
        v-if="index < rows.length - 1"
        class="absolute bottom-0 left-[5px] top-3 w-px bg-outline-gray-2"
      ></span>
      <span
        class="relative mt-1.5 h-[11px] w-[11px] shrink-0 rounded-full border-2 border-surface-white"
        :class="dotClass(row.decision)"
      ></span>
      <div class="flex min-w-0 flex-1 flex-col gap-1">
        <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span class="text-base font-medium text-ink-gray-8">
            {{ row.stage }}
          </span>
          <Badge
            :label="__(row.decision || '')"
            :theme="decisionTheme(row.decision)"
            variant="subtle"
          />
          <span class="text-sm text-ink-gray-5">
            <template v-if="row.by_user">
              {{ person(row.by_user) }}
              <span class="text-ink-gray-4">({{ row.by_user }})</span> ·
            </template>
            {{ stamp(row.on_date) }}
          </span>
        </div>
        <p
          v-if="(row.remarks || '').trim()"
          class="whitespace-pre-wrap text-sm text-ink-gray-7"
        >
          {{ row.remarks }}
        </p>
      </div>
    </li>
  </ol>
</template>

<script setup lang="ts">
import { __ } from "@/translation.ts";
import { useUserStore } from "@/stores/user";
import { Badge, dayjs } from "frappe-ui";
import { computed } from "vue";

const props = defineProps<{
  modelValue: Record<string, any>[] | undefined;
}>();

const userStore = useUserStore();
const rows = computed(() => props.modelValue || []);

// Decisions are free text ("Approved", "Rejected", "Account Closed"), so the
// colour follows the word rather than a fixed list.
function tone(decision: string | undefined): "red" | "green" | "gray" {
  const text = String(decision || "").toLowerCase();
  if (text.includes("reject")) return "red";
  if (text.includes("approv") || text.includes("closed")) return "green";
  return "gray";
}

function decisionTheme(decision: string | undefined) {
  return tone(decision);
}

function dotClass(decision: string | undefined) {
  const colour = tone(decision);
  if (colour === "red") return "bg-surface-red-4";
  if (colour === "green") return "bg-surface-green-3";
  return "bg-surface-gray-4";
}

function stamp(value: string | undefined) {
  return value ? dayjs(value).format("DD MMM YYYY, hh:mm a") : "";
}

function person(email: string) {
  return userStore.getUser(email)?.full_name || email;
}
</script>
