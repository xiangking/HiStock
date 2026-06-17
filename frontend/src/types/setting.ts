export type MemoryItem = {
  id: number;
  content: string;
};

export type ModelProvider = {
  provider: string;
};

export type ProviderModelInfo = {
  model_id: string;
  model_name: string;
};

export type ProviderDetail = {
  api_key: string;
  api_key_url: string;
  base_url: string;
  is_default: boolean;
  default_model_id: string;
  models: ProviderModelInfo[];
};

// --- Model availability check ---
export type CheckModelRequest = {
  provider?: string;
  model_id?: string;
  api_key?: string;
};

export type CheckModelResult = {
  ok: boolean;
  provider: string;
  model_id: string;
  status?: string;
  error?: string;
};

export type DataSourceInfo = {
  id: string;
  name: string;
  description: string;
  free_tier: string;
  markets: string[];
  data_types: string[];
  limitations: string[];
  docs_url: string;
  implemented: boolean;
  requires_api_key: boolean;
  default_startup_enabled: boolean;
  startup_enabled: boolean;
};

export type DataSourceListData = {
  sources: DataSourceInfo[];
};

export type StorageSettings = {
  data_dir: string;
  default_data_dir: string;
  config_path: string;
  exists?: boolean;
  restart_required?: boolean;
};
