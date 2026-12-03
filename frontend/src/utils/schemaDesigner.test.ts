import { describe, expect, it } from 'vitest';
import {
  createEmptySchema,
  createEmptyTable,
  isValidSchemaKey,
  normalizeSchemaForSubmit,
  parseEnumValuesInput,
  validateSchema,
  validateSchemaField,
  validateSchemaTable
} from '@/utils/schemaDesigner';

describe('isValidSchemaKey', () => {
  it('accepts lowercase keys with digits and underscores', () => {
    expect(isValidSchemaKey('orders')).toBe(true);
    expect(isValidSchemaKey('order_no')).toBe(true);
    expect(isValidSchemaKey('a1')).toBe(true);
  });

  it('rejects invalid keys', () => {
    expect(isValidSchemaKey('')).toBe(false);
    expect(isValidSchemaKey('Orders')).toBe(false);
    expect(isValidSchemaKey('1orders')).toBe(false);
    expect(isValidSchemaKey('order-no')).toBe(false);
  });
});

describe('validateSchemaField', () => {
  it('requires enum values for enum fields', () => {
    const error = validateSchemaField({ key: 'status', type: 'enum' }, 'orders');
    expect(error).toMatch(/枚举/);
  });

  it('rejects enumValues on non-enum fields', () => {
    const error = validateSchemaField(
      { key: 'name', type: 'string', enumValues: ['a'] },
      'orders'
    );
    expect(error).toMatch(/enumValues/);
  });

  it('accepts valid enum field', () => {
    const error = validateSchemaField(
      { key: 'status', type: 'enum', enumValues: ['draft', 'done'] },
      'orders'
    );
    expect(error).toBeNull();
  });

  it('rejects description longer than max length', () => {
    const error = validateSchemaField(
      { key: 'order_no', type: 'string', description: 'x'.repeat(129) },
      'orders'
    );
    expect(error).toMatch(/描述不能超过/);
  });

  it('accepts valid description', () => {
    const error = validateSchemaField(
      { key: 'order_no', type: 'string', description: '业务订单号' },
      'orders'
    );
    expect(error).toBeNull();
  });
});

describe('validateSchemaTable', () => {
  it('requires at least one field', () => {
    const errors = validateSchemaTable({
      key: 'orders',
      displayName: '订单',
      fields: []
    });
    expect(errors.some((e) => e.includes('至少需要一个字段'))).toBe(true);
  });

  it('detects duplicate field keys', () => {
    const errors = validateSchemaTable({
      key: 'orders',
      displayName: '订单',
      fields: [
        { key: 'order_no', type: 'string' },
        { key: 'order_no', type: 'text' }
      ]
    });
    expect(errors.some((e) => e.includes('重复'))).toBe(true);
  });
});

describe('validateSchema', () => {
  it('requires at least one table', () => {
    expect(validateSchema({ tables: [] })).toEqual(['schema 至少包含一张表']);
  });

  it('detects duplicate table keys', () => {
    const schema = {
      tables: [
        {
          key: 'orders',
          displayName: '订单',
          fields: [{ key: 'order_no', type: 'string' as const }]
        },
        {
          key: 'orders',
          displayName: '订单副本',
          fields: [{ key: 'order_no', type: 'string' as const }]
        }
      ]
    };
    expect(validateSchema(schema).some((e) => e.includes('表 key 重复'))).toBe(true);
  });

  it('accepts valid schema', () => {
    const schema = {
      tables: [
        {
          key: 'orders',
          displayName: '订单',
          fields: [
            { key: 'order_no', type: 'string' as const, required: true },
            { key: 'status', type: 'enum' as const, enumValues: ['draft', 'done'] }
          ]
        }
      ]
    };
    expect(validateSchema(schema)).toEqual([]);
  });
});

describe('parseEnumValuesInput', () => {
  it('splits comma and Chinese comma separated values', () => {
    expect(parseEnumValuesInput('draft, done，shipped')).toEqual(['draft', 'done', 'shipped']);
  });
});

describe('normalizeSchemaForSubmit', () => {
  it('trims keys and omits false required flag', () => {
    const normalized = normalizeSchemaForSubmit({
      tables: [
        {
          key: ' orders ',
          displayName: ' 订单 ',
          fields: [
            { key: ' order_no ', type: 'string', required: true, description: ' 业务订单号 ' },
            { key: 'status', type: 'enum', enumValues: ['draft', ' done '] },
            { key: 'remark', type: 'text', description: '   ' }
          ]
        }
      ]
    });
    expect(normalized.tables[0].key).toBe('orders');
    expect(normalized.tables[0].displayName).toBe('订单');
    expect(normalized.tables[0].fields[0]).toEqual({
      key: 'order_no',
      type: 'string',
      required: true,
      description: '业务订单号'
    });
    expect(normalized.tables[0].fields[1].enumValues).toEqual(['draft', 'done']);
    expect(normalized.tables[0].fields[2]).toEqual({
      key: 'remark',
      type: 'text'
    });
  });
});

describe('createEmptySchema', () => {
  it('starts with one table and one field', () => {
    const schema = createEmptySchema();
    expect(schema.tables).toHaveLength(1);
    expect(schema.tables[0].fields).toHaveLength(1);
    expect(createEmptyTable().fields).toHaveLength(1);
  });
});
