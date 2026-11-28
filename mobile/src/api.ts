import { createApiClient } from '@rise/api-client';

import { API_URL } from './config';

export const api = createApiClient({ baseUrl: API_URL, locale: 'ru' });
