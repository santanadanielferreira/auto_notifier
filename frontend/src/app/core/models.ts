export interface JsonSchemaProperty {
  type?: string;
  format?: string;
  title?: string;
  description?: string;
  default?: unknown;
  enum?: string[];
  minLength?: number;
  anyOf?: Array<{ type?: string; format?: string; enum?: string[] }>;
}

export interface JsonSchemaObject {
  type?: string;
  required?: string[];
  properties?: Record<string, JsonSchemaProperty>;
}

export interface ModuleDescriptor {
  slug: string;
  name: string;
  description: string;
  category: string;
  accent_color: string;
  execution_mode: 'http' | 'browser';
  default_interval_minutes: number;
  requires_auth_session: boolean;
  config_schema: JsonSchemaObject;
}

export interface NotifierDescriptor {
  channel_type: string;
  name: string;
  description: string;
  config_schema: JsonSchemaObject;
}

export interface Watcher {
  id: number;
  name: string;
  module_slug: string;
  config_json: Record<string, unknown>;
  schedule_type: 'interval' | 'cron';
  schedule_value: string;
  is_active: boolean;
  allow_public_signup: boolean;
  status: string;
  last_state_json: Record<string, unknown>;
  last_summary: string | null;
  has_session_data: boolean;
  last_run_at: string | null;
  last_match_at: string | null;
  next_run_at: string | null;
  channel_ids: number[];
  subscriptions_count: number;
  created_at: string;
  updated_at: string;
}

export interface WatcherPayload {
  name: string;
  module_slug?: string;
  config_json: Record<string, unknown>;
  schedule_type: 'interval' | 'cron';
  schedule_value: string;
  is_active: boolean;
  allow_public_signup: boolean;
  channel_ids: number[];
}

export interface NotificationChannel {
  id: number;
  name: string;
  channel_type: string;
  config: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CheckRun {
  id: number;
  watcher_id: number;
  watcher_name: string | null;
  started_at: string;
  finished_at: string;
  duration_ms: number;
  status: string;
  summary: string;
  notified: boolean;
  error_message: string | null;
  payload_json: Record<string, unknown>;
}

export interface Subscriber {
  id: number;
  name: string;
  phone: string;
  email: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface WatcherSubscription {
  id: number;
  watcher_id: number;
  subscriber_id: number;
  subscriber_name: string;
  subscriber_phone: string;
  target_date: string | null;
  preferred_posts: string | null;
  last_notified_value: string | null;
  is_active: boolean;
  created_at: string;
}

export interface PublicWatcherInfo {
  id: number;
  name: string;
  module_slug: string;
  module_name: string;
  description: string;
  category: string;
  accent_color: string;
  status: string;
  last_summary: string | null;
  last_run_at: string | null;
  subscriptions_count: number;
  allow_public_signup: boolean;
}

export type MarketplaceItem = PublicWatcherInfo;
