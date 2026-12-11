// Mirrors backend/app/modules/integrations/schemas.py.

export interface ProviderStatus {
  configured: boolean;
  connected: boolean;
  account_email: string | null;
}

export interface IntegrationStatus {
  google: ProviderStatus;
  zoom: ProviderStatus;
}
