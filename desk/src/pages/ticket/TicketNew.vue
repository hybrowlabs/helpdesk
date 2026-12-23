<template>
  <div class="flex flex-col overflow-y-auto">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs :items="breadcrumbs" />
      </template>
      <template #right-header>
        <CustomActions
          v-if="template.data?._customActions"
          :actions="template.data?._customActions"
        />
      </template>
    </LayoutHeader>
    <!-- Container -->
    <div
      class="flex flex-col gap-5 py-6 h-full flex-1 self-center overflow-auto mx-auto w-full max-w-4xl px-5"
    >
      <!-- custom fields descriptions -->
      <div v-if="Boolean(template.data?.about)" class="">
        <div class="prose-f" v-html="sanitize(template.data.about)" />
      </div>
      <!-- custom fields -->
      <div
        class="grid grid-cols-1 gap-4 sm:grid-cols-3"
        v-if="Boolean(visibleFields)"
      >
        <UniInput
          v-for="field in visibleFields"
          :key="field.fieldname"
          :field="field"
          :value="templateFields[field.fieldname]"
          @change="
            (e) => handleOnFieldChange(e, field.fieldname, field.fieldtype)
          "
        >
          <template v-if="field.fieldname === 'priority'" #label-extra>
            <template
              v-if="
                ticketPriorityResource.dataMap[templateFields[field.fieldname]]
                  ?.description
              "
            >
              <Tooltip
                :text="
                  ticketPriorityResource.dataMap[
                    templateFields[field.fieldname]
                  ].description.trim()
                "
              >
                <lucide-circle-question-mark class="h-4 w-4 text-ink-gray-6" />
              </Tooltip>
            </template>
          </template>
        </UniInput>
      </div>
      <!-- existing fields -->
      <div
        class="flex flex-col"
        :class="(subject.length >= 2 || description.length) && 'gap-5'"
      >
        <div class="flex flex-col gap-2">
          <span class="block text-sm text-ink-gray-6">
            {{ __("Subject") }}
            <span class="place-self-center text-ink-red-5"> * </span>
          </span>
          <FormControl
            v-model="subject"
            type="text"
            :placeholder="__('A short description')"
            maxlength="140"
          />
        </div>
        <SearchArticles
          v-if="isCustomerPortal"
          :query="subject"
          class="shadow"
        />
        <div v-if="isCustomerPortal">
          <h4
            v-show="subject.length <= 2 && description.length === 0"
            class="text-p-sm text-ink-gray-4 ms-1"
          >
            {{ __("Please enter a subject to continue") }}
          </h4>
          <TicketTextEditor
            v-show="subject.length > 2 || description.length > 0"
            ref="editor"
            v-model:attachments="attachments"
            v-model:content="description"
            :placeholder="__('Detailed explanation')"
            expand
            :uploadFunction="(file:any)=>uploadFunction(file)"
          >
            <template #bottom-right>
              <Button
                :label="__('Submit')"
                theme="gray"
                variant="solid"
                :disabled="
                  $refs.editor?.editor?.isEmpty || ticket.loading || !subject
                "
                @click="() => ticket.submit()"
              />
            </template>
          </TicketTextEditor>
        </div>
      </div>

      <!-- for agent portal -->
      <div v-if="!isCustomerPortal">
        <TicketTextEditor
          ref="editor"
          v-model:attachments="attachments"
          v-model:content="description"
          :placeholder="__('Detailed explanation')"
          expand
          :uploadFunction="(file:any)=>uploadFunction(file)"
        >
          <template #bottom-right>
            <Button
              :label="__('Submit')"
              theme="gray"
              variant="solid"
              :disabled="
                $refs.editor?.editor?.isEmpty || ticket.loading || !subject
              "
              @click="() => ticket.submit()"
            />
          </template>
        </TicketTextEditor>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { LayoutHeader, UniInput } from "@/components";
import {
  handleLinkFieldUpdate,
  handleSelectFieldUpdate,
  parseField,
  setupCustomizations,
} from "@/composables/formCustomisation";
import { useAuthStore } from "@/stores/auth";
import { globalStore } from "@/stores/globalStore";
import { capture } from "@/telemetry";
import { __ } from "@/translation";
import { Field } from "@/types";
import { isCustomerPortal, uploadFunction } from "@/utils";
import {
  Breadcrumbs,
  Button,
  call,
  createListResource,
  createResource,
  FormControl,
  usePageMeta,
} from "frappe-ui";
import { useOnboarding } from "frappe-ui/frappe";
import sanitizeHtml from "sanitize-html";
import { computed, defineAsyncComponent, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import SearchArticles from "../../components/SearchArticles.vue";
const TicketTextEditor = defineAsyncComponent(
  () => import("./TicketTextEditor.vue")
);

interface P {
  templateId?: string;
}

const props = withDefaults(defineProps<P>(), {
  templateId: "",
});

const route = useRoute();
const router = useRouter();
const { $dialog } = globalStore();
const { updateOnboardingStep } = useOnboarding("helpdesk");
const { isManager, userId: userID } = useAuthStore();
// Pre-filled by the command palette's "Create ticket …" fallback.
const subject = ref(String(route.query.subject ?? ""));
const description = ref("");
const attachments = ref([]);
const templateFields = reactive({});
let lastAutoSubject = "";
let lastAutoDescription = "";

const template = createResource({
  url: "helpdesk.helpdesk.doctype.hd_ticket_template.api.get_one",
  makeParams: () => ({
    name: props.templateId || "Default",
  }),
  auto: true,
  onSuccess: (data) => {
    description.value = data.description_template || "";
    oldFields = window.structuredClone(data.fields || []);
    setupCustomizations(template, {
      doc: templateFields,
      call,
      router,
      $dialog,
      applyFilters,
      // The subject and description are plain refs on this page, not template
      // fields, so a form script cannot reach them through `doc`. Pass setters
      // so a script can prefill them — e.g. from the chosen ticket type.
      setSubject: (value: string) => {
        subject.value = value ?? "";
      },
      setDescription: (value: string) => {
        description.value = value ?? "";
      },
      getSubject: () => subject.value,
      getDescription: () => description.value,
    });
    setupTemplateFields(data.fields);
  },
});

function setupTemplateFields(fields) {
  fields.forEach((field: Field) => {
    templateFields[field.fieldname] = "";
  });
}

const ticketPriorityResource = createListResource({
  doctype: "HD Ticket Priority",
  fields: ["name", "description"],
  auto: true,
  cache: "ticketPriorities",
});

let oldFields = [];

function applyFilters(fieldname: string, filters: any = null) {
  const f: Field = template.data.fields.find((f) => f.fieldname === fieldname);
  if (!f) return;
  if (f.fieldtype === "Select") {
    handleSelectFieldUpdate(f, fieldname, filters, templateFields, oldFields);
  } else if (f.fieldtype === "Link") {
    handleLinkFieldUpdate(f, fieldname, filters, templateFields, oldFields);
  }
}

const customOnChange = computed(() => template.data?._customOnChange);

const visibleFields = computed(() => {
  let _fields = template.data?.fields?.filter(
    (f) => !isCustomerPortal.value || !f.hide_from_customer
  );
  if (!_fields) return [];
  return _fields.map((field) => parseField(field, templateFields));
});

function formatIntakeSubject(template: string, customer: string) {
  if (!customer) return template;
  if (/\{Client Name\}/i.test(template)) {
    return template.replace(/\{Client Name\}/gi, customer);
  }
  const base = template.trimEnd();
  if (!base) return customer;
  const separator = /[-:]\s*$/.test(base) ? " " : " - ";
  return `${base}${separator}${customer}`;
}

function escapeHtml(value: string) {
  return value.replace(
    /[&<>"']/g,
    (character) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      }[character])
  );
}

function withClientLine(content: string, customer: string) {
  return content.replace(
    /(<p>\s*Client:)\s*(.*?)(<\/p>)/i,
    (_match, prefix, _value, suffix) =>
      `${prefix}${customer ? ` ${escapeHtml(customer)}` : ""}${suffix}`
  );
}

// Ticket types whose subject and description are filled from the type's own
// intake text, with the client's name and ID dropped in. Each is a workflow
// ticket whose first screen is the Stock Transfer / Account Closure form.
const INTAKE_TYPES = ["Stock Transfer", "Account Closure"];

function withSourceLine(content: string, clientId: string) {
  return content.replace(
    /(<p>\s*(?:Source DP \/ Client ID|Client ID \/ DP ID):)\s*(.*?)(<\/p>)/i,
    (_match, prefix, _value, suffix) =>
      `${prefix}${clientId ? ` ${escapeHtml(clientId)}` : ""}${suffix}`
  );
}

async function applyStockTransferIntake(canUpdateSubject: boolean) {
  const customer = String(templateFields.customer || "");
  const intake = await call("philips_captial.pc_core.type_intake.get_intake", {
    ticket_type: String(templateFields.ticket_type || "Stock Transfer"),
    customer,
  });
  if (!intake) return;

  const clientId = String(intake.client_id || "");
  if (canUpdateSubject) {
    subject.value = formatIntakeSubject(intake.subject || "", customer);
    lastAutoSubject = subject.value;
  }

  const current = description.value;
  const useTemplate =
    !current ||
    current === lastAutoDescription ||
    current === intake.description;
  const base = useTemplate ? intake.description || "" : current;
  const updated = withSourceLine(withClientLine(base, customer), clientId);
  if (updated !== current) description.value = updated;
  if (useTemplate) lastAutoDescription = updated;
}

async function handleOnFieldChange(
  e: any,
  fieldname: string,
  fieldtype: string
) {
  templateFields[fieldname] = e.value;
  const isIntakeField = fieldname === "ticket_type" || fieldname === "customer";
  const canUpdateSubject = !subject.value || subject.value === lastAutoSubject;
  const canUpdateDescription =
    !description.value || description.value === lastAutoDescription;
  const fieldDependentFns = customOnChange.value?.[fieldname];
  const pendingFieldChanges: Promise<unknown>[] = [];

  if (
    fieldname === "ticket_type" &&
    !isCustomerPortal.value &&
    (fieldDependentFns?.size || INTAKE_TYPES.includes(templateFields.ticket_type))
  ) {
    if (canUpdateSubject) subject.value = "";
    if (canUpdateDescription) description.value = "";
  }

  if (fieldDependentFns) {
    fieldDependentFns.forEach((fn: Function) => {
      const result = fn(e.value, fieldtype);
      if (isIntakeField) pendingFieldChanges.push(Promise.resolve(result));
    });
  }

  if (!isIntakeField || isCustomerPortal.value) return;

  try {
    await Promise.all(pendingFieldChanges);
  } finally {
    if (fieldname === "ticket_type") {
      if (INTAKE_TYPES.includes(templateFields.ticket_type)) {
        await applyStockTransferIntake(canUpdateSubject);
      } else {
        if (canUpdateSubject) lastAutoSubject = subject.value;
        if (canUpdateDescription) lastAutoDescription = description.value;
      }
    } else if (INTAKE_TYPES.includes(templateFields.ticket_type)) {
      await applyStockTransferIntake(canUpdateSubject);
    } else if (canUpdateSubject) {
      lastAutoSubject = subject.value;
    }
  }
}

const ticket = createResource({
  url: "helpdesk.helpdesk.doctype.hd_ticket.api.new",
  debounce: 300,
  makeParams: () => ({
    doc: {
      description: description.value,
      subject: subject.value,
      template: props.templateId,
      ...templateFields,
    },
    attachments: attachments.value,
  }),
  validate: (params) => {
    const fields = visibleFields.value?.filter((f) => f.required) || [];
    const toVerify = [...fields, "subject", "description"];
    for (const field of toVerify) {
      if (!params.doc[field.fieldname || field]) {
        return `${field.label || field} is required`;
      }
    }
  },
  onSuccess: (data) => {
    router.push({
      name: isCustomerPortal.value ? "TicketCustomer" : "TicketAgent",
      params: {
        ticketId: data.name,
      },
    });
    if (isManager) {
      updateOnboardingStep("create_first_ticket", true, false, () =>
        localStorage.setItem("firstTicket", data.name)
      );
    }
  },
});

function sanitize(html: string) {
  return sanitizeHtml(html, {
    allowedTags: sanitizeHtml.defaults.allowedTags.concat(["img"]),
  });
}

const breadcrumbs = computed(() => {
  const items = [
    {
      label: __("Tickets"),
      route: {
        name: isCustomerPortal.value ? "TicketsCustomer" : "TicketsAgent",
      },
    },
    {
      label: __("New Ticket"),
      route: {
        name: "TicketNew",
      },
    },
  ];
  return items;
});

usePageMeta(() => ({
  title: __("New Ticket"),
}));

onMounted(() => {
  capture("new_ticket_page", {
    data: {
      user: userID,
    },
  });
});
</script>
