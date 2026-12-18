// Types mirroring the FastAPI response schemas.

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface FieldError {
  field: string;
  message: string;
}

export interface Role {
  id: number;
  code: string;
  name: string;
  user_type: 'CONTRACTOR' | 'CLMS';
}

export interface Me {
  id: number;
  username: string;
  email: string;
  full_name: string;
  mobile: string | null;
  user_type: 'CONTRACTOR' | 'CLMS';
  contractor_id: number | null;
  contractor_name: string | null;
  contractor_status: string | null;
  contractor_reference_no: string | null;
  roles: Role[];
  permissions: string[];
  all_units_access: boolean;
  last_login_at: string | null;
}

export interface Scope {
  id?: number;
  client_id: number;
  legal_entity_id: number | null;
  unit_id: number | null;
}

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  mobile: string | null;
  user_type: string;
  contractor_id: number | null;
  is_active: boolean;
  all_units_access: boolean;
  last_login_at: string | null;
  locked_until: string | null;
  roles: Role[];
  scopes: Scope[];
  created_at: string;
}

export interface Unit {
  id: number;
  legal_entity_id: number;
  code: string;
  name: string;
  address: string | null;
  state: string | null;
  external_code: string | null;
  is_active: boolean;
}
export interface LegalEntity {
  id: number;
  client_id: number;
  code: string;
  name: string;
  external_code: string | null;
  is_active: boolean;
  units: Unit[];
}
export interface Client {
  id: number;
  code: string;
  name: string;
  external_code: string | null;
  is_active: boolean;
  legal_entities: LegalEntity[];
}

export interface Lookup {
  id: number;
  category: string;
  code: string;
  label: string;
  sort_order: number;
  attributes: Record<string, unknown> | null;
  is_active: boolean;
}

export interface Contact {
  id?: number;
  contact_person: string;
  designation: string | null;
  mobile: string;
  email: string;
  alternate_mobile: string | null;
  is_primary?: boolean;
}

export interface Mapping {
  id?: number;
  client_id: number;
  client_name?: string | null;
  legal_entity_id: number;
  legal_entity_name?: string | null;
  unit_id: number;
  unit_name?: string | null;
  contractor_category: string | null;
  service_type: string | null;
  is_active?: boolean;
}

export interface Contractor {
  id: number;
  reference_no: string;
  external_code: string | null;
  status: string;
  name: string;
  company_type: string | null;
  registration_number: string | null;
  pan: string | null;
  gstin: string | null;
  registered_address: string | null;
  communication_address: string | null;
  state: string | null;
  district: string | null;
  pin_code: string | null;
  bank_name: string | null;
  bank_branch: string | null;
  account_holder: string | null;
  account_number: string | null;
  ifsc_code: string | null;
  submitted_at: string | null;
  approved_at: string | null;
  last_remarks: string | null;
  created_at: string;
  updated_at: string;
  contacts: Contact[];
  mappings: Mapping[];
  editable: boolean;
}

export interface ContractorListItem {
  id: number;
  reference_no: string;
  name: string;
  company_type: string | null;
  pan: string | null;
  gstin: string | null;
  state: string | null;
  status: string;
  submitted_at: string | null;
  approved_at: string | null;
  created_at: string;
  contact_person: string | null;
  contact_mobile: string | null;
  contact_email: string | null;
  units: string[];
}

export interface CompletenessItem {
  key: string;
  label: string;
  ok: boolean;
  section: string;
}

export interface ApprovalEvent {
  id: number;
  action: string;
  from_status?: string | null;
  to_status?: string;
  remarks: string | null;
  acted_by: number | null;
  acted_by_name: string | null;
  acted_at: string;
  version?: number | null;
  document_id?: number;
}

export interface AuditEvent {
  id: number;
  action: string;
  summary: string | null;
  username: string | null;
  created_at: string;
}

export interface Licence {
  id: number;
  contractor_id: number;
  contractor_name: string | null;
  contractor_reference_no: string | null;
  client_id: number;
  client_name: string | null;
  legal_entity_id: number;
  legal_entity_name: string | null;
  unit_id: number;
  unit_name: string | null;
  licence_number: string;
  licence_type: string;
  licence_type_label: string | null;
  is_mandatory_type: boolean;
  issuing_authority: string | null;
  issue_date: string;
  expiry_date: string;
  approved_manpower: number;
  work_location: string | null;
  remarks: string | null;
  approval_status: string;
  review_remarks: string | null;
  submitted_at: string | null;
  approved_at: string | null;
  renewal_count: number;
  created_at: string;
  validity: string | null;
  days_to_expiry: number | null;
  deployed_count: number | null;
  open_renewal_id: number | null;
  open_renewal_status: string | null;
}

export interface Renewal {
  id: number;
  licence_id: number;
  contractor_id: number;
  contractor_name: string | null;
  status: string;
  previous_licence_number: string;
  previous_issue_date: string;
  previous_expiry_date: string;
  previous_approved_manpower: number;
  new_licence_number: string;
  new_issue_date: string;
  new_expiry_date: string;
  new_approved_manpower: number;
  issuing_authority: string | null;
  work_location: string | null;
  application_remarks: string | null;
  review_remarks: string | null;
  submitted_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  licence_number: string | null;
  licence_type: string | null;
  unit_name: string | null;
}

export interface WorkOrder {
  id: number;
  work_order_number: string;
  client_id: number;
  client_name: string | null;
  legal_entity_id: number;
  legal_entity_name: string | null;
  unit_id: number;
  unit_name: string | null;
  contractor_id: number | null;
  contractor_name: string | null;
  department: string | null;
  work_description: string;
  work_order_type: string | null;
  start_date: string;
  end_date: string;
  original_end_date: string;
  contract_value: string | null;
  approved_manpower: number;
  status: string;
  remarks: string | null;
  created_at: string;
  deployed_count: number;
  available_positions: number;
  validity: string | null;
  days_to_expiry: number | null;
  extension_count: number;
  acknowledged_at: string | null;
  assignments?: {
    id: number;
    contractor_id: number;
    assigned_at: string;
    acknowledged_at: string | null;
    acknowledgement_remarks: string | null;
    is_current: boolean;
  }[];
  extensions?: {
    id: number;
    previous_end_date: string;
    new_end_date: string;
    previous_manpower: number;
    new_manpower: number;
    reason: string | null;
    extended_at: string;
  }[];
}

export interface Employee {
  id: number;
  contractor_id: number;
  contractor_name: string | null;
  employee_code: string;
  name: string;
  date_of_birth: string;
  gender: string;
  father_spouse_name: string | null;
  mobile: string | null;
  email: string | null;
  address: string | null;
  emergency_contact_name: string | null;
  emergency_contact_number: string | null;
  date_of_joining: string;
  client_id: number | null;
  client_name: string | null;
  legal_entity_id: number | null;
  legal_entity_name: string | null;
  unit_id: number | null;
  unit_name: string | null;
  department: string | null;
  designation: string | null;
  category: string | null;
  shift: string | null;
  current_work_order_id: number | null;
  work_order_number: string | null;
  status: string;
  exit_date: string | null;
  exit_reason: string | null;
  uan: string | null;
  esi_number: string | null;
  id_proof_type: string | null;
  id_proof_number: string | null;
  created_at: string;
  updated_at: string;
  documents_complete: boolean;
  missing_documents: string[];
  warnings: string[];
}

export interface Deployment {
  id: number;
  work_order_id: number;
  work_order_number: string | null;
  unit_id: number;
  from_date: string;
  to_date: string | null;
  is_current: boolean;
  end_reason: string | null;
  remarks: string | null;
}

export interface DocumentCategory {
  id: number;
  code: string;
  name: string;
  entity_type: string;
  group_name: string;
  is_mandatory: boolean;
  requires_expiry: boolean;
  requires_number: boolean;
  allowed_extensions: string[] | null;
  max_size_mb: number | null;
  sort_order: number;
  description: string | null;
  is_active: boolean;
}

export interface DocumentRecord {
  id: number;
  contractor_id: number | null;
  contractor_name: string | null;
  category_id: number;
  category_code: string;
  category_name: string;
  group_name: string;
  entity_type: string;
  entity_id: number | null;
  unit_id: number | null;
  title: string | null;
  document_number: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  version: number;
  root_document_id: number | null;
  previous_version_id: number | null;
  is_current: boolean;
  status: string;
  review_remarks: string | null;
  reviewed_at: string | null;
  original_filename: string;
  content_type: string;
  file_size: number;
  created_at: string;
  created_by: number | null;
  expiry_status: string | null;
  days_to_expiry: number | null;
  duplicate_of: number | null;
}

export interface Requirement {
  category_id: number;
  code: string;
  name: string;
  is_mandatory: boolean;
  requires_expiry: boolean;
  requires_number: boolean;
  allowed_extensions: string[] | null;
  document: DocumentRecord | null;
}

export interface Notification {
  id: number;
  event: string;
  title: string;
  message: string;
  severity: 'info' | 'success' | 'warning' | 'error';
  entity_type: string | null;
  entity_id: number | null;
  link: string | null;
  is_read: boolean;
  read_at: string | null;
  email_status: string | null;
  created_at: string;
}

export interface ReportColumn {
  key: string;
  label: string;
  width: number;
  type: 'text' | 'date' | 'datetime' | 'number';
}

export interface ReportDef {
  key: string;
  title: string;
  description: string;
  columns: ReportColumn[];
  filters: string[];
}

export interface ReportResult {
  key: string;
  title: string;
  columns: ReportColumn[];
  total: number;
  page: number;
  page_size: number;
  items: Record<string, unknown>[];
}

export interface Setting {
  key: string;
  value: unknown;
  default: unknown;
  category: string;
  description: string;
  kind: 'int' | 'bool' | 'int_list' | 'str_list';
  updated_at: string | null;
}

export interface AuditLog {
  id: number;
  user_id: number | null;
  username: string | null;
  contractor_id: number | null;
  action: string;
  entity_type: string;
  entity_id: number | null;
  summary: string | null;
  changes: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface LoginHistory {
  id: number;
  user_id: number | null;
  username: string;
  event: string;
  success: boolean;
  reason: string | null;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

export interface ExpiryItem {
  type: 'LICENCE' | 'WORK_ORDER' | 'DOCUMENT';
  id: number;
  title: string;
  contractor_name: string | null;
  unit_name: string | null;
  date: string;
  days_left: number;
  link: string;
}

export interface StatusCount {
  status: string;
  count: number;
}

export interface Activity {
  id: number;
  action: string;
  entity_type: string;
  entity_id: number | null;
  summary: string | null;
  username: string | null;
  created_at: string;
}

export interface ContractorDashboard {
  contractor: { id: number | null; name: string | null; status: string | null; reference_no: string | null };
  cards: Record<string, number>;
  work_order_status: StatusCount[];
  employee_strength: { work_order_number: string; unit_name: string | null; approved: number; deployed: number }[];
  employee_status: StatusCount[];
  document_status: StatusCount[];
  expiry_calendar: ExpiryItem[];
  upcoming_expiries: ExpiryItem[];
  recent_activities: Activity[];
  pending_tasks: { type: string; title: string; link: string; severity: 'warning' | 'error' | 'info' }[];
  notifications: { id: number; title: string; message: string; severity: string; is_read: boolean; link: string | null; created_at: string }[];
}

export interface AdminDashboard {
  cards: Record<string, number>;
  contractor_status: StatusCount[];
  licence_validity: StatusCount[];
  work_order_status: StatusCount[];
  document_status: StatusCount[];
  employees_by_unit: { name: string; count: number }[];
  employees_by_contractor: { name: string; count: number }[];
  registration_trend: { month: string; count: number }[];
  approval_queue: { type: string; id: number; title: string; submitted_at: string | null; link: string }[];
  upcoming_expiries: ExpiryItem[];
  recent_activities: Activity[];
}

export interface ImportRow {
  row_number: number;
  data: Record<string, string | null>;
  work_order_id: number | null;
  errors: FieldError[];
  valid: boolean;
}

export interface ImportPreview {
  import_id: string;
  headers: string[];
  mapping: Record<string, string | null>;
  fields: { key: string; label: string; required: boolean }[];
  total: number;
  valid: number;
  invalid: number;
  rows: ImportRow[];
}

export interface ComplianceSummary {
  contractor_id: number;
  contractor_name: string | null;
  generated_on: string;
  compliance_score: number;
  summary: string;
  upcoming_deadlines: { date: string; item: string; days_left: number }[];
  missing_items: string[];
  risks: string[];
}

export interface Extraction {
  document_id: number;
  provider: string;
  fields: { field: string; value: string | number; confidence: number; source: string }[];
  warnings: string[];
  text_available: boolean;
  requires_confirmation: boolean;
}

export interface PublicConfig {
  app_name: string;
  timezone: string;
  max_upload_mb: number;
  allowed_extensions: string[];
  self_registration: boolean;
  ai_provider: string;
  enums: Record<string, string[]>;
}
