<script setup lang="ts">
withDefaults(
  defineProps<{
    currentPage: number
    pageSize: number
    total: number
    pageSizes?: number[]
  }>(),
  {
    pageSizes: () => [6, 12, 24, 48],
  },
)

const emit = defineEmits<{
  (event: 'update:currentPage', value: number): void
  (event: 'update:pageSize', value: number): void
}>()

function handlePageChange(value: number) {
  emit('update:currentPage', value)
}

function handleSizeChange(value: number) {
  emit('update:pageSize', value)
}
</script>

<template>
  <div class="app-pagination">
    <el-select
      class="page-size-select"
      :model-value="pageSize"
      popper-class="app-pagination-size-popper"
      :teleported="false"
      @change="handleSizeChange"
    >
      <el-option
        v-for="size in pageSizes"
        :key="size"
        :label="`${size}条/页`"
        :value="size"
      />
    </el-select>

    <el-pagination
      class="page-number-control"
      :current-page="currentPage"
      :page-size="pageSize"
      :total="total"
      layout="prev, pager, next"
      @current-change="handlePageChange"
    />

    <span class="total-text">共 {{ total }} 条</span>
  </div>
</template>

<style scoped>
.app-pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 18px;
  width: 100%;
  margin-top: 30px;
  flex-wrap: wrap;
}

.page-size-select {
  width: 190px;
}

.page-size-select :deep(.el-select__wrapper) {
  min-height: 48px;
  border-radius: 8px;
  border: 1px solid #d8dde4;
  background: #fff;
  box-shadow: none;
  padding: 0 16px;
}

.page-size-select :deep(.el-select__selected-item) {
  color: #20242a;
  font-size: 16px;
}

.page-size-select :deep(.el-select__caret) {
  color: #222;
  font-size: 16px;
}

.page-number-control :deep(.el-pagination) {
  --el-pagination-button-width: 40px;
  --el-pagination-button-height: 40px;
}

.page-number-control :deep(.btn-prev),
.page-number-control :deep(.btn-next),
.page-number-control :deep(.el-pager li) {
  min-width: 40px;
  height: 40px;
  margin: 0 4px;
  border-radius: 8px;
  border: 1px solid #e1e5ea;
  background: #fff;
  color: #20242a;
  font-size: 16px;
  font-weight: 500;
  transition:
    color 0.2s,
    border-color 0.2s,
    background-color 0.2s;
}

.page-number-control :deep(.btn-prev:hover),
.page-number-control :deep(.btn-next:hover),
.page-number-control :deep(.el-pager li:hover) {
  color: #16834a;
  border-color: #16834a;
}

.page-number-control :deep(.el-pager li.is-active) {
  color: #16834a;
  border-color: #16834a;
  background: #f0faf4;
  font-weight: 700;
}

.page-number-control :deep(.btn-prev:disabled),
.page-number-control :deep(.btn-next:disabled) {
  color: #b8bec8;
  border-color: #edf0f3;
  background: #f8fafb;
}

.total-text {
  color: #4b5563;
  font-size: 16px;
  white-space: nowrap;
}

:global(.app-pagination-size-popper) {
  border-radius: 8px;
  border: 1px solid #e2e7ec;
  box-shadow: 0 12px 28px rgba(20, 32, 44, 0.12);
}

:global(.app-pagination-size-popper .el-select-dropdown__list) {
  padding: 6px 0;
}

:global(.app-pagination-size-popper .el-select-dropdown__item) {
  height: 42px;
  line-height: 42px;
  font-size: 15px;
}

:global(.app-pagination-size-popper .el-select-dropdown__item.is-selected) {
  color: #16834a;
  font-weight: 700;
  background: #f0faf4;
}

:global(.app-pagination-size-popper .el-popper__arrow::before) {
  border-color: #e2e7ec;
}

@media (max-width: 640px) {
  .app-pagination {
    gap: 12px;
  }

  .page-size-select {
    width: min(190px, 100%);
  }

  .page-number-control {
    order: 3;
    width: 100%;
    display: flex;
    justify-content: center;
  }
}
</style>
