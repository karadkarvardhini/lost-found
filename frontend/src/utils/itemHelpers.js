import { getApiBaseUrl } from '../api/client';

export const ITEM_CATEGORIES = [
  { value: 'electronics', label: 'Electronics' },
  { value: 'wallet_bag', label: 'Wallets & Bags' },
  { value: 'keys', label: 'Keys' },
  { value: 'documents', label: 'IDs & Documents' },
  { value: 'accessories', label: 'Accessories & Jewelry' },
  { value: 'clothing', label: 'Clothing' },
  { value: 'pets', label: 'Pets' },
  { value: 'other', label: 'Other' },
];

export function getCategoryLabel(value) {
  return ITEM_CATEGORIES.find((c) => c.value === value)?.label || 'Other';
}

export function resolveImageUrl(url) {
  if (!url) return null;
  if (url.startsWith('http://') || url.startsWith('https://')) return url;
  return `${getApiBaseUrl()}${url.startsWith('/') ? '' : '/'}${url}`;
}

export function formatEventDate(isoString) {
  if (!isoString) return 'Unknown time';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return 'Unknown time';
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date);
}
