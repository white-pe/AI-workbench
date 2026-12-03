import { describe, expect, it } from 'vitest';
import { createEmptySchema, normalizeSchemaForSubmit, validateSchema } from '@/utils/schemaDesigner';

describe('useDataSourceCreate validation flow', () => {
  it('rejects empty name via validateSchema path', () => {
    const schema = createEmptySchema();
    const errors = validateSchema(normalizeSchemaForSubmit(schema));
    expect(errors.length).toBeGreaterThan(0);
  });

  it('accepts valid schema for submit', () => {
    const normalized = normalizeSchemaForSubmit({
      tables: [
        {
          key: 'orders',
          displayName: '订单',
          fields: [{ key: 'order_no', type: 'string', required: true }]
        }
      ]
    });
    expect(validateSchema(normalized)).toEqual([]);
    expect(normalized.tables[0].key).toBe('orders');
  });
});
