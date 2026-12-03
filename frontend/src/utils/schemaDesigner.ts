import type {
  DeDataSourceSchemaCreate,
  DeSchemaField,
  DeSchemaFieldType,
  DeSchemaTable
} from '@/api/dataSources';

export const SCHEMA_KEY_PATTERN = /^[a-z][a-z0-9_]*$/;
export const SCHEMA_FIELD_DESCRIPTION_MAX_LENGTH = 128;

export const SCHEMA_FIELD_TYPES: Array<{ value: DeSchemaFieldType; label: string }> = [
  { value: 'string', label: '字符串' },
  { value: 'text', label: '长文本' },
  { value: 'number', label: '整数' },
  { value: 'decimal', label: '小数' },
  { value: 'boolean', label: '布尔' },
  { value: 'datetime', label: '日期时间' },
  { value: 'json', label: 'JSON' },
  { value: 'enum', label: '枚举' }
];

export function isValidSchemaKey(key: string): boolean {
  return SCHEMA_KEY_PATTERN.test(key);
}

export function createEmptyField(): DeSchemaField {
  return { key: '', type: 'string', required: false };
}

export function createEmptyTable(): DeSchemaTable {
  return {
    key: '',
    displayName: '',
    fields: [createEmptyField()]
  };
}

export function createEmptySchema(): DeDataSourceSchemaCreate {
  return { tables: [createEmptyTable()] };
}

export function validateSchemaField(field: DeSchemaField, tableKey: string): string | null {
  if (!field.key.trim()) {
    return `表 ${tableKey || '（未命名）'}：字段 key 不能为空`;
  }
  if (!isValidSchemaKey(field.key)) {
    return `字段 ${field.key}：key 须以小写字母开头，仅含小写字母、数字或下划线`;
  }
  if (field.type === 'enum') {
    const values = field.enumValues ?? [];
    if (values.length === 0) {
      return `字段 ${field.key}：枚举类型须提供至少一个取值`;
    }
    const seen = new Set<string>();
    for (const value of values) {
      const trimmed = value.trim();
      if (!trimmed) {
        return `字段 ${field.key}：枚举取值不能为空`;
      }
      if (seen.has(trimmed)) {
        return `字段 ${field.key}：枚举取值重复「${trimmed}」`;
      }
      seen.add(trimmed);
    }
  } else if (field.enumValues && field.enumValues.length > 0) {
    return `字段 ${field.key}：非枚举类型不可设置 enumValues`;
  }
  const description = field.description?.trim();
  if (description && description.length > SCHEMA_FIELD_DESCRIPTION_MAX_LENGTH) {
    return `字段 ${field.key}：描述不能超过 ${SCHEMA_FIELD_DESCRIPTION_MAX_LENGTH} 个字符`;
  }
  return null;
}

export function validateSchemaTable(table: DeSchemaTable): string[] {
  const errors: string[] = [];
  const tableLabel = table.key || '（未命名）';

  if (!table.key.trim()) {
    errors.push('表 key 不能为空');
  } else if (!isValidSchemaKey(table.key)) {
    errors.push(`表 ${table.key}：key 须以小写字母开头，仅含小写字母、数字或下划线`);
  }
  if (!table.displayName.trim()) {
    errors.push(`表 ${tableLabel}：显示名称不能为空`);
  }
  if (!table.fields.length) {
    errors.push(`表 ${tableLabel}：至少需要一个字段`);
    return errors;
  }

  const seenFieldKeys = new Set<string>();
  for (const field of table.fields) {
    const fieldError = validateSchemaField(field, table.key);
    if (fieldError) {
      errors.push(fieldError);
    } else if (seenFieldKeys.has(field.key)) {
      errors.push(`表 ${tableLabel}：字段 key 重复「${field.key}」`);
    } else {
      seenFieldKeys.add(field.key);
    }
  }
  return errors;
}

export function validateSchema(schema: DeDataSourceSchemaCreate): string[] {
  const errors: string[] = [];
  if (!schema.tables.length) {
    return ['schema 至少包含一张表'];
  }

  const seenTableKeys = new Set<string>();
  for (const table of schema.tables) {
    const tableErrors = validateSchemaTable(table);
    errors.push(...tableErrors);
    if (table.key && seenTableKeys.has(table.key)) {
      errors.push(`表 key 重复「${table.key}」`);
    } else if (table.key) {
      seenTableKeys.add(table.key);
    }
  }
  return errors;
}

export function parseEnumValuesInput(raw: string): string[] {
  return raw
    .split(/[,，\n]/)
    .map((part) => part.trim())
    .filter(Boolean);
}

export function formatEnumValuesInput(values: string[] | undefined): string {
  return (values ?? []).join(', ');
}

export function normalizeSchemaForSubmit(schema: DeDataSourceSchemaCreate): DeDataSourceSchemaCreate {
  return {
    tables: schema.tables.map((table) => ({
      key: table.key.trim(),
      displayName: table.displayName.trim(),
      fields: table.fields.map((field) => {
        const normalized: DeSchemaField = {
          key: field.key.trim(),
          type: field.type,
          ...(field.required ? { required: true } : {})
        };
        if (field.type === 'enum') {
          normalized.enumValues = parseEnumValuesInput(formatEnumValuesInput(field.enumValues));
        }
        const description = field.description?.trim();
        if (description) {
          normalized.description = description;
        }
        return normalized;
      })
    }))
  };
}
