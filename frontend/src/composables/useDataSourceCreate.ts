import { ref } from 'vue';
import { ElMessage } from 'element-plus';
import { ApiError } from '@/api/client';
import * as dataSourcesApi from '@/api/dataSources';
import {
  createEmptySchema,
  normalizeSchemaForSubmit,
  validateSchema
} from '@/utils/schemaDesigner';
import type { DeDataSourceSchemaCreate } from '@/api/dataSources';

export function useDataSourceCreate() {
  const name = ref('');
  const description = ref('');
  const schema = ref<DeDataSourceSchemaCreate>(createEmptySchema());
  const submitting = ref(false);

  function resetForm() {
    name.value = '';
    description.value = '';
    schema.value = createEmptySchema();
  }

  function validateForm(): string | null {
    const trimmed = name.value.trim();
    if (!trimmed) {
      return '请填写业务数据库名称';
    }
    const normalized = normalizeSchemaForSubmit(schema.value);
    const errors = validateSchema(normalized);
    if (errors.length) {
      return errors[0];
    }
    return null;
  }

  async function submitCreate(): Promise<dataSourcesApi.DeDataSourceSummary | null> {
    const error = validateForm();
    if (error) {
      ElMessage.warning(error);
      return null;
    }

    const trimmed = name.value.trim();
    const normalized = normalizeSchemaForSubmit(schema.value);
    submitting.value = true;
    try {
      const created = await dataSourcesApi.createDataSource({
        name: trimmed,
        description: description.value.trim() || undefined,
        schema: normalized,
        connectionMode: 'shared'
      });
      return created;
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '创建失败';
      ElMessage.error(msg);
      return null;
    } finally {
      submitting.value = false;
    }
  }

  return {
    name,
    description,
    schema,
    submitting,
    resetForm,
    validateForm,
    submitCreate
  };
}
