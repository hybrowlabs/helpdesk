<template>
  <p v-if="!steps.length" class="text-sm text-ink-gray-6">
    {{ doc.status === 'Rejected' ? __('Execution is not applicable to a rejected case.') : __('Execution starts after management approval.') }}
  </p>
  <ol v-else class="execution-timeline min-w-0 py-1">
    <li
      v-for="(step, index) in steps"
      :key="step.stage"
      :aria-current="step.active ? 'step' : undefined"
      class="flex min-w-0 gap-2 sm:gap-4"
    >
      <div class="timeline-rail" :class="{ completed: step.done, current: step.active }">
        <span class="timeline-number">{{ index + 1 }}</span>
        <span v-if="index < steps.length - 1" class="timeline-line" aria-hidden="true" />
      </div>
      <article
        class="min-w-0 flex-1 rounded-xl border p-3 [overflow-wrap:anywhere] sm:p-4"
        :class="[
          index < steps.length - 1 && 'mb-3',
          step.active ? 'border-amber-500 bg-surface-amber-1 shadow-sm' : 'border-outline-gray-2 bg-surface-gray-1',
        ]"
      >
        <div class="flex min-h-6 flex-wrap items-center justify-between gap-2">
          <h3 class="text-base font-semibold" :class="step.active || step.done ? 'text-ink-gray-9' : 'text-ink-gray-6'">
            {{ step.label }}
          </h3>
          <Badge :theme="step.done ? 'green' : step.active ? 'orange' : 'gray'" :label="step.status" variant="subtle" />
        </div>
        <p v-if="step.active" class="mt-2 text-sm leading-5 text-ink-gray-7">{{ step.hint }}</p>
        <slot v-if="step.active" name="remarks" />
        <div
          v-for="(event, i) in step.events"
          :key="i"
          class="mt-3 grid gap-2 border-t border-outline-gray-2 pt-3"
          :class="{ 'event-with-remarks': event.remarks?.trim() }"
        >
          <div class="min-w-0">
            <div class="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
              <p class="text-sm font-medium text-ink-gray-8">{{ __(event.decision) }}</p>
              <time v-if="event.on_date" class="text-xs text-ink-gray-6">{{ dayjs(event.on_date).format('DD MMM YYYY, hh:mm a') }}</time>
            </div>
            <p v-if="event.by_user" class="mt-1 text-sm text-ink-gray-6">{{ users.getUser(event.by_user)?.full_name || event.by_user }}</p>
          </div>
          <div v-if="event.remarks?.trim()" class="min-w-0 rounded-md border border-outline-gray-2 bg-surface-white p-3">
            <p class="text-xs font-medium text-ink-gray-6">{{ __('Remarks') }}</p>
            <p class="mt-1 whitespace-pre-wrap text-sm leading-5 text-ink-gray-8">{{ event.remarks.trim() }}</p>
          </div>
        </div>
      </article>
    </li>
  </ol>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { Badge, dayjs } from "frappe-ui";
import { useUserStore } from "@/stores/user";
import { __ } from "@/translation.ts";

// `stageLabels` maps a stage to the name the desk configured for it; a stage it
// does not name keeps its own. Only what is displayed changes, never the stage.
const props = defineProps<{
  doc: Record<string, any>;
  requiresDp: boolean;
  stageLabels?: Record<string, string>;
}>();
const users = useUserStore();

type ExecutionEvent = {
  stage: string;
  decision: string;
  remarks?: string;
  by_user?: string;
  on_date?: string;
};

const stageName = (stage: string) => props.stageLabels?.[stage] || __(stage);
const holdStage = "ISIN Activation Hold";
const stages = [
  ["DP Execution", "Complete DP Execution", "Complete DP execution or put the case on hold for ISIN activation."],
  ["CSS Execution", "Complete CSS Execution", "Complete CSS execution to send the case to Payments."],
  ["Payments Execution", "Complete Payments Execution", "Complete payments to send the case to CSS for final review."],
  ["CSS Final Review", "Complete CSS Final Review", "Complete the final CSS review to hand over to Account Opening."],
  ["Account Opening Execution", "Complete Closure", "Complete the closure after the account is closed."],
] as const;

const steps = computed(() => {
  const { status, closed_by, closed_on } = props.doc;
  const approvals: ExecutionEvent[] = props.doc.approvals ?? [];
  const held = status === holdStage;
  const current = held ? "DP Execution" : status;
  const currentIndex = stages.findIndex(([stage]) => stage === current);
  const preview = currentIndex < 0 && status !== "Closure Completed" && status !== "Rejected";
  // Waiving the initial document hold does not remove DP execution.
  return stages.flatMap(([stage, decision, hint], index) => {
    if (preview && stage === "DP Execution" && !props.requiresDp) return [];

    // Keep repeated hold/release cycles in approval order under DP.
    const events = approvals.filter(row => row.decision?.trim() && (
      row.stage === stage || (stage === "DP Execution" && row.stage === holdStage)
    ));
    const active = current === stage;
    const final = stage === "Account Opening Execution" && status === "Closure Completed";
    // Do not invent skipped steps or a final review for legacy closures.
    if (!preview && !events.length && !final && !active && (currentIndex < 0 || index < currentIndex)) return [];

    const completion = events.findIndex(row => row.decision === decision);
    if (final) {
      const entry = events[completion];
      const closure = {
        stage, decision, remarks: entry?.remarks,
        by_user: entry?.by_user || closed_by,
        on_date: entry?.on_date || closed_on,
      };
      if (entry) events[completion] = closure;
      else events.push(closure);
    }
    const done = !active && (completion >= 0 || final);
    return [{
      stage, label: stageName(stage), active, done, events,
      status: done ? __("Completed") : !active ? __("Upcoming") : held ? props.stageLabels?.[holdStage] || __("ISIN hold") : __("In progress"),
      hint: held && active ? __("Release the hold after ISIN activation to resume DP execution.") : __(hint),
    }];
  });
});
</script>

<style scoped>
.timeline-rail {
  position: relative;
  flex: 0 0 2rem;
  align-self: stretch;
  padding-top: 0.75rem;
}
.timeline-number {
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border-radius: 50%;
  font-weight: 600;
  color: #334155;
  background: #e2e8f0;
}
.timeline-line {
  position: absolute;
  left: calc(50% - 1px);
  width: 2px;
  top: 2.75rem;
  bottom: -0.75rem;
  background: #94a3b8;
}
.completed .timeline-number,
.completed .timeline-line {
  background: #047857;
  color: white;
}
.current .timeline-number {
  background: #fbbf24;
  color: #422006;
}

/* Keep the rail vertical; only the contents of a step adapt to the pane. */
.execution-timeline {
  container-type: inline-size;
  width: 100%;
  max-width: 70rem;
}
@container (min-width: 52rem) {
  .event-with-remarks {
    grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
    align-items: center;
    gap: 1.5rem;
  }
  .event-with-remarks time {
    flex-basis: 100%;
  }
}
</style>
