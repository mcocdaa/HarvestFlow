/* eslint-disable react-refresh/only-export-components */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { message } from 'antd';
import dayjs from 'dayjs';
import 'dayjs/locale/zh-cn';
import 'dayjs/locale/en';

export type Locale = 'zh' | 'en';

export const STORAGE_KEY = 'harvestflow_lang';

const LOCALE_CHANGE_EVENT = 'harvestflow:locale-change';

export const getStoredLocale = (): Locale => {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved === 'en') return 'en';
      if (saved === 'zh') return 'zh';
    }
  } catch {
    // ignore storage errors
  }
  return 'zh';
};

export const MESSAGES: Record<Locale, Record<string, string>> = {
  zh: {
    'nav.dashboard': '概览',
    'nav.sessions': '会话',
    'nav.review': '审核',
    'nav.collect': '采集',
    'nav.export': '导出',
    'nav.plugins': '插件',
    'nav.github': 'GitHub 仓库',
    'common.noData': '暂无数据',
    'status.raw': '待清洗',
    'status.curated': '待审核',
    'status.approved': '已通过',
    'status.rejected': '已拒绝',
    'status.all': '全部',
    'sort.recent': '最新优先',
    'sort.oldest': '最早优先',
    'role.user': '用户',
    'role.assistant': 'AI 助手',
    'role.system': '系统',
    'review.queue': '待审队列',
    'review.searchPlaceholder': '搜索 ID / 角色...',
    'review.prev': '上一个 (K)',
    'review.next': '下一个 (J)',
    'review.dialogue': '对话内容',
    'review.collapseTools': '折叠工具日志 (T)',
    'review.expandTools': '展开工具日志 (T)',
    'review.editReply': '编辑 AI 回复 (E)',
    'review.exitEdit': '退出编辑 (Esc)',
    'review.toolOutput': '工具结果',
    'review.toolError': '工具错误',
    'review.toolCall': '工具调用',
    'review.originalRejected': '原始回复 (Rejected)',
    'review.editedChosen': '修正后回复 (Chosen)',
    'review.decision': '评审决策',
    'review.scoreTitle': '质量评分 (直按 1~5 键)',
    'review.autoScore': '自动评分对比',
    'review.notes': '评审意见',
    'review.notesPlaceholder': '可选评审备注，最多 200 字',
    'review.approve': '通过评审',
    'review.reject': '拒绝',
    'review.shortcutsTitle': '极速全键盘操作指南',
    'review.shortcutApprove': '通过并切下一条',
    'review.shortcutReject': '拒绝并切下一条',
    'review.shortcutStar': '设定质量星级',
    'review.shortcutNav': '在队列中上下切换',
    'review.shortcutTools': '折叠/展开工具日志',
    'review.shortcutEdit': '编辑 AI 回复与 Diff',
  },
  en: {
    'nav.dashboard': 'Dashboard',
    'nav.sessions': 'Sessions',
    'nav.review': 'Review',
    'nav.collect': 'Collector',
    'nav.export': 'Exporter',
    'nav.plugins': 'Plugins',
    'nav.github': 'GitHub Repo',
    'common.noData': 'No data',
    'status.raw': 'Raw',
    'status.curated': 'Pending',
    'status.approved': 'Approved',
    'status.rejected': 'Rejected',
    'status.all': 'All',
    'sort.recent': 'Newest',
    'sort.oldest': 'Oldest',
    'role.user': 'User',
    'role.assistant': 'Assistant',
    'role.system': 'System',
    'review.queue': 'Queue',
    'review.searchPlaceholder': 'Search ID / role...',
    'review.prev': 'Prev (K)',
    'review.next': 'Next (J)',
    'review.dialogue': 'Dialogue',
    'review.collapseTools': 'Collapse Tools (T)',
    'review.expandTools': 'Expand Tools (T)',
    'review.editReply': 'Edit Reply (E)',
    'review.exitEdit': 'Exit Edit (Esc)',
    'review.toolOutput': 'Tool Output',
    'review.toolError': 'Tool Error',
    'review.toolCall': 'Tool Call',
    'review.originalRejected': 'Original (Rejected)',
    'review.editedChosen': 'Edited (Chosen)',
    'review.decision': 'Decision',
    'review.scoreTitle': 'Score (Keys 1~5)',
    'review.autoScore': 'Auto Score',
    'review.notes': 'Review Notes',
    'review.notesPlaceholder': 'Optional review notes (max 200 chars)',
    'review.approve': 'Approve',
    'review.reject': 'Reject',
    'review.shortcutsTitle': 'Keyboard Shortcuts',
    'review.shortcutApprove': 'Approve & Next',
    'review.shortcutReject': 'Reject & Next',
    'review.shortcutStar': 'Set Star Rating',
    'review.shortcutNav': 'Prev / Next Item',
    'review.shortcutTools': 'Toggle Tool Logs',
    'review.shortcutEdit': 'Edit & DPO Diff',
  },
};

interface BilingualEntry {
  key?: string;
  zh: string;
  en: string;
  domain?: 'role' | 'task' | 'tag';
}

// Single source of truth for dynamic UI/system labels; reverse lookup maps are derived below.
const DYNAMIC_BILINGUAL_TABLE: readonly BilingualEntry[] = [
  // Plugin names, authors & manifest descriptions
  { key: 'collectors/openclaw:name', zh: 'OpenClaw 采集器', en: 'OpenClaw Collector' },
  { key: 'curators/openclaw:name', zh: 'OpenClaw 清洗器', en: 'OpenClaw Curator' },
  { key: 'openclaw', zh: 'OpenClaw 采集器', en: 'OpenClaw Collector' },
  { key: 'pii_cleaner', zh: 'PII 隐私清洗器', en: 'PII Cleaner' },
  { key: 'Reviewer Example', zh: '自动评分审核器', en: 'Score Reviewer' },
  { key: 'Infisical Service', zh: 'Infisical 密钥服务', en: 'Infisical Secret Service' },
  { key: 'HarvestFlow Team', zh: 'HarvestFlow 团队', en: 'HarvestFlow Team' },
  { key: 'HarvestFlow', zh: 'HarvestFlow 团队', en: 'HarvestFlow Team' },
  { key: 'default', zh: '默认人工审核器', en: 'Default Human Reviewer' },
  {
    key: 'OpenClaw Agent session collector - reads from local OpenClaw session files',
    zh: 'OpenClaw 会话采集器 — 从本地 OpenClaw 会话目录自动读取轨迹',
    en: 'OpenClaw Agent session collector - reads from local OpenClaw session files',
  },
  {
    key: 'OpenClaw curator - AI-powered quality assessment',
    zh: 'OpenClaw 智能清洗器 — 基于大模型的轨迹质量评分与高价值筛选',
    en: 'OpenClaw curator - AI-powered quality assessment',
  },
  {
    key: 'PII & Secret Redactor - automatically masks API keys, bearer tokens, phone numbers and emails',
    zh: 'PII 与密钥脱敏清洗器 — 自动掩码 API 密钥、Bearer Token、手机号与邮箱',
    en: 'PII & Secret Redactor - automatically masks API keys, bearer tokens, phone numbers and emails',
  },
  {
    key: 'Infisical SDK integration for secrets management',
    zh: 'Infisical 密钥管理服务集成',
    en: 'Infisical SDK integration for secrets management',
  },
  {
    key: 'Default human reviewer - basic review interface',
    zh: '默认人工审核器 — 标准会话审核工作台',
    en: 'Default human reviewer - basic review interface',
  },
  {
    zh: '示例审核插件 - 贡献扩展字段并在审批前校验（默认停用）',
    en: 'Sample reviewer plugin - adds custom review fields and pre-approval validation (disabled by default)',
  },
  // Reviewer plugin extra fields, options & validation messages
  { zh: '数据质量', en: 'Data Quality' },
  { zh: '使用场景', en: 'Use Case' },
  { zh: '需要复查', en: 'Needs Follow-up' },
  { zh: '请输入该会话的使用场景', en: 'Enter the use case for this session' },
  { zh: '请输入使用场景', en: 'Enter use case' },
  { zh: '优秀', en: 'Excellent' },
  { zh: '良好', en: 'Good' },
  { zh: '一般', en: 'Fair' },
  { zh: '较差', en: 'Poor' },
  { zh: '会话消息不足 2 条，不允许通过', en: 'Session has fewer than 2 messages and cannot be approved' },
  {
    zh: '数据质量标记为「较差」时不允许直接通过',
    en: 'Cannot approve directly when Data Quality is marked as Poor',
  },
  // Agent roles
  { key: 'devops_agent', zh: 'SRE 运维专家', en: 'SRE & DevOps Specialist', domain: 'role' },
  { key: 'sre_agent', zh: 'SRE 运维专家', en: 'SRE Specialist', domain: 'role' },
  { key: 'code_refactor_agent', zh: '代码重构专家', en: 'Code Refactoring Specialist', domain: 'role' },
  { key: 'security_agent', zh: '安全审计专家', en: 'Security Auditor', domain: 'role' },
  { key: 'db_architect', zh: '数据库架构师', en: 'Database Architect', domain: 'role' },
  { key: 'dba_agent', zh: '数据库管理员', en: 'Database Administrator', domain: 'role' },
  { key: 'arch_agent', zh: '系统架构师', en: 'System Architect', domain: 'role' },
  { key: 'qa_agent', zh: '质量测试工程师', en: 'QA Engineer', domain: 'role' },
  { key: 'data_eng', zh: '数据工程师', en: 'Data Engineer', domain: 'role' },
  { key: 'backend_dev', zh: '后端研发', en: 'Backend Developer', domain: 'role' },
  { key: 'frontend_dev', zh: '前端研发', en: 'Frontend Developer', domain: 'role' },
  { key: 'req_analyst', zh: '需求分析', en: 'Requirements Analyst', domain: 'role' },
  { key: 'tester', zh: '测试工程师', en: 'QA Engineer', domain: 'role' },
  { key: 'qa_ops', zh: '质量测试', en: 'QA & Test Specialist', domain: 'role' },
  { key: 'security_auditor', zh: '安全审计员', en: 'Security Auditor', domain: 'role' },
  { key: 'assistant', zh: 'AI 助手', en: 'AI Assistant', domain: 'role' },
  { key: 'unknown', zh: '未分类', en: 'Uncategorized', domain: 'role' },
  { key: 'openclaw-tui', zh: 'OpenClaw 终端助手', en: 'OpenClaw TUI Agent', domain: 'role' },
  { key: 'codex', zh: 'Codex 编程助手', en: 'Codex Agent', domain: 'role' },
  { key: 'coding_assistant', zh: '编程助手', en: 'Coding Assistant', domain: 'role' },
  // Task types
  { key: 'k8s_deployment_fix', zh: 'K8s 部署排障', en: 'K8s Deployment Fix', domain: 'task' },
  { key: 'memory_leak_fix', zh: '内存泄漏修复', en: 'Memory Leak Remediation', domain: 'task' },
  { key: 'sqlite_optimization', zh: 'SQLite 性能优化', en: 'SQLite Concurrency Tuning', domain: 'task' },
  { key: 'security_audit', zh: '安全审计', en: 'Security Vulnerability Audit', domain: 'task' },
  { key: 'conversation', zh: '通用对话', en: 'General Conversation', domain: 'task' },
  { key: 'coding', zh: '代码开发', en: 'Code Engineering', domain: 'task' },
  { key: 'debugging', zh: '缺陷调试', en: 'Bug Triage & Debugging', domain: 'task' },
  { key: 'testing', zh: '测试验证', en: 'Test Verification', domain: 'task' },
  { key: 'refactoring', zh: '代码重构', en: 'Code Refactoring', domain: 'task' },
  { key: 'feature_dev', zh: '功能研发', en: 'Feature Development', domain: 'task' },
  { key: 'bug_fix', zh: '缺陷修复', en: 'Bug Fix', domain: 'task' },
  { key: 'bugfix', zh: '缺陷修复', en: 'Bug Fix', domain: 'task' },
  { key: 'feature', zh: '新特性', en: 'Feature Development', domain: 'task' },
  { key: 'performance_tuning', zh: '性能优化', en: 'Performance Tuning', domain: 'task' },
  { key: 'arch_design', zh: '架构设计', en: 'Architecture Design', domain: 'task' },
  { key: 'code_generation', zh: '代码生成', en: 'Code Generation', domain: 'task' },
  // Technical tags
  { key: 'security', zh: '安全审计', en: 'Security', domain: 'tag' },
  { key: 'sqli', zh: 'SQL 注入', en: 'SQL Injection', domain: 'tag' },
  { key: 'sql', zh: 'SQL 查询', en: 'SQL', domain: 'tag' },
  { key: 'python', zh: 'Python', en: 'Python', domain: 'tag' },
  { key: 'asyncio', zh: '异步并发', en: 'AsyncIO', domain: 'tag' },
  { key: 'fastapi', zh: 'FastAPI', en: 'FastAPI', domain: 'tag' },
  { key: 'memory-leak', zh: '内存泄漏', en: 'Memory Leak', domain: 'tag' },
  { key: 'k8s', zh: 'K8s 容器', en: 'K8s', domain: 'tag' },
  { key: 'production', zh: '生产环境', en: 'Production', domain: 'tag' },
  { key: 'oom', zh: '内存溢出', en: 'OOM', domain: 'tag' },
  { key: 'troubleshooting', zh: '故障排查', en: 'Troubleshooting', domain: 'tag' },
  { key: 'sqlite', zh: 'SQLite', en: 'SQLite', domain: 'tag' },
  { key: 'wal', zh: 'WAL 日志', en: 'WAL', domain: 'tag' },
  { key: 'concurrency', zh: '并发控制', en: 'Concurrency', domain: 'tag' },
  { key: 'database', zh: '数据库', en: 'Database', domain: 'tag' },
  { key: 'bug-fix', zh: '缺陷修复', en: 'Bug Fix', domain: 'tag' },
  { key: 'review', zh: '代码审查', en: 'Code Review', domain: 'tag' },
  { key: 'deployment', zh: '部署运维', en: 'Deployment', domain: 'tag' },
  { key: 'config', zh: '配置管理', en: 'Configuration', domain: 'tag' },
  { key: 'optimization', zh: '性能优化', en: 'Optimization', domain: 'tag' },
  { key: 'refactor', zh: '代码重构', en: 'Refactoring', domain: 'tag' },
  { key: 'documentation', zh: '文档规范', en: 'Documentation', domain: 'tag' },
  // Export formats & DPO markers
  { key: 'openai_messages', zh: 'OpenAI 消息', en: 'OpenAI Messages' },
  { key: 'openai', zh: 'OpenAI 消息', en: 'OpenAI Messages' },
  { key: 'sharegpt', zh: 'ShareGPT', en: 'ShareGPT' },
  { key: 'alpaca', zh: 'Alpaca', en: 'Alpaca' },
  { key: 'dpo', zh: 'DPO', en: 'DPO' },
  { zh: '[DPO 人工修正]', en: '[DPO Human Fix]' },
  // Backend FastAPI error messages
  {
    key: 'No sessions found with the given filters',
    zh: '未找到符合筛选条件的会话',
    en: 'No sessions found with the given filters',
  },
  { key: 'Session not found', zh: '会话不存在', en: 'Session not found' },
  { key: 'Failed to import session', zh: '导入会话失败', en: 'Failed to import session' },
  { key: 'Export file not found', zh: '导出文件不存在', en: 'Export file not found' },
  { key: 'No files selected', zh: '未选择任何文件', en: 'No files selected' },
  { key: 'No valid export files found', zh: '未找到有效的导出文件', en: 'No valid export files found' },
  { key: 'curator disabled', zh: '清洗器已禁用', en: 'Curator disabled' },
  { key: 'collector disabled', zh: '采集器已禁用', en: 'Collector disabled' },
  { key: 'Folder path is required', zh: '目录路径不能为空', en: 'Folder path is required' },
  { key: 'Folder does not exist', zh: '目录不存在', en: 'Folder does not exist' },
  { key: 'File not found', zh: '文件不存在', en: 'File not found' },
  { key: 'Invalid status', zh: '状态无效', en: 'Invalid status' },
  {
    key: 'Cannot disable the last active reviewer',
    zh: '不能停用最后一个启用中的审核器',
    en: 'Cannot disable the last active reviewer',
  },
];

const CJK_CHAR_RE = /[\u3400-\u9fff\uf900-\ufaff]/;

export const DYNAMIC_EN_EXACT: Record<string, string> = {};
export const DYNAMIC_ZH_EXACT: Record<string, string> = {};

for (const entry of DYNAMIC_BILINGUAL_TABLE) {
  if (entry.key) {
    DYNAMIC_EN_EXACT[entry.key] = entry.en;
    DYNAMIC_ZH_EXACT[entry.key] = entry.zh;
  }
  if (!DYNAMIC_EN_EXACT[entry.zh]) {
    DYNAMIC_EN_EXACT[entry.zh] = entry.en;
  }
  if (!DYNAMIC_ZH_EXACT[entry.en]) {
    DYNAMIC_ZH_EXACT[entry.en] = entry.zh;
  }
}

export const ROLE_CANONICAL_SLUGS = DYNAMIC_BILINGUAL_TABLE.filter(
  (entry): entry is BilingualEntry & { key: string } => entry.domain === 'role' && Boolean(entry.key)
).map((entry) => entry.key);

export const TASK_CANONICAL_SLUGS = DYNAMIC_BILINGUAL_TABLE.filter(
  (entry): entry is BilingualEntry & { key: string } => entry.domain === 'task' && Boolean(entry.key)
).map((entry) => entry.key);

export const TAG_CANONICAL_SLUGS = DYNAMIC_BILINGUAL_TABLE.filter(
  (entry): entry is BilingualEntry & { key: string } => entry.domain === 'tag' && Boolean(entry.key)
).map((entry) => entry.key);

export const toCanonicalSlug = (
  val: string | undefined | null,
  domain?: 'role' | 'task' | 'tag',
  fallbackCanonical?: string | null
): string => {
  if (!val) return '';
  const trimmed = val.trim();
  if (!trimmed) return '';

  if (fallbackCanonical) {
    const fb = fallbackCanonical.trim();
    if (
      trimmed === fb ||
      trimmed === DYNAMIC_ZH_EXACT[fb] ||
      trimmed === DYNAMIC_EN_EXACT[fb] ||
      trimmed === translateDynamicText(fb, 'zh') ||
      trimmed === translateDynamicText(fb, 'en')
    ) {
      return fb;
    }
  }

  const candidates =
    domain === 'role'
      ? ROLE_CANONICAL_SLUGS
      : domain === 'task'
        ? TASK_CANONICAL_SLUGS
        : domain === 'tag'
          ? TAG_CANONICAL_SLUGS
          : [...ROLE_CANONICAL_SLUGS, ...TASK_CANONICAL_SLUGS, ...TAG_CANONICAL_SLUGS];

  for (const slug of candidates) {
    if (
      trimmed === slug ||
      trimmed === DYNAMIC_ZH_EXACT[slug] ||
      trimmed === DYNAMIC_EN_EXACT[slug]
    ) {
      return slug;
    }
  }

  for (const [slug, zhLabel] of Object.entries(DYNAMIC_ZH_EXACT)) {
    if (trimmed === zhLabel && !CJK_CHAR_RE.test(slug)) {
      return slug;
    }
  }
  for (const [slug, enLabel] of Object.entries(DYNAMIC_EN_EXACT)) {
    if (trimmed === enLabel && !CJK_CHAR_RE.test(slug)) {
      return slug;
    }
  }

  return trimmed;
};

const ACRONYM_MAP: Record<string, string> = {
  sre: 'SRE',
  k8s: 'K8s',
  db: 'DB',
  sql: 'SQL',
  api: 'API',
  pii: 'PII',
  qa: 'QA',
  llm: 'LLM',
  sft: 'SFT',
  dpo: 'DPO',
  io: 'I/O',
};

const formatSnakeCaseToTitle = (slug: string): string =>
  slug
    .split('_')
    .map((word) => ACRONYM_MAP[word.toLowerCase()] || word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');

export const translateDynamicText = (rawText: string | undefined | null, locale: Locale): string => {
  if (!rawText) return '';
  const text = rawText.replace(/\uD83D\uDCDD\s*/g, '');
  const trimmed = text.trim();
  if (/^oc_[0-9a-f]{16,}$/i.test(trimmed)) {
    return locale === 'zh' ? 'OpenClaw 助手' : 'OpenClaw Agent';
  }
  if (locale === 'en') {
    if (DYNAMIC_EN_EXACT[text]) {
      return DYNAMIC_EN_EXACT[text];
    }
    if (DYNAMIC_EN_EXACT[trimmed]) {
      return DYNAMIC_EN_EXACT[trimmed];
    }
    if (text.includes('\n')) {
      return text
        .split('\n')
        .map((line) => (line ? translateDynamicText(line, locale) : ''))
        .join('\n');
    }
    if (/^\[DPO\s*人工修正\]/i.test(trimmed)) {
      const rest = trimmed.replace(/^\[DPO\s*人工修正\]\s*[：:]?\s*/i, '');
      const translatedRest = rest ? translateDynamicText(rest, 'en') : '';
      return translatedRest ? `[DPO Human Fix]: ${translatedRest}` : '[DPO Human Fix]';
    }
    if (/^[a-z0-9]+(_[a-z0-9]+)+$/.test(trimmed)) {
      return formatSnakeCaseToTitle(trimmed);
    }
    return text;
  }
  if (locale === 'zh') {
    if (DYNAMIC_ZH_EXACT[text]) {
      return DYNAMIC_ZH_EXACT[text];
    }
    if (DYNAMIC_ZH_EXACT[trimmed]) {
      return DYNAMIC_ZH_EXACT[trimmed];
    }
    if (text.includes('\n')) {
      return text
        .split('\n')
        .map((line) => (line ? translateDynamicText(line, locale) : ''))
        .join('\n');
    }
    if (/^\[DPO\s*Human\s*Fix\]/i.test(trimmed)) {
      const rest = trimmed.replace(/^\[DPO\s*Human\s*Fix\]\s*[：:]?\s*/i, '');
      const translatedRest = rest ? translateDynamicText(rest, 'zh') : '';
      return translatedRest ? `[DPO 人工修正]: ${translatedRest}` : '[DPO 人工修正]';
    }
    if (/^score\s+(\d+(?:\.\d+)?)\s*(>=|<=|>|<|==)\s*threshold\s+(\d+(?:\.\d+)?)$/i.test(trimmed)) {
      return trimmed.replace(
        /^score\s+(\d+(?:\.\d+)?)\s*(>=|<=|>|<|==)\s*threshold\s+(\d+(?:\.\d+)?)$/i,
        '评分 $1 $2 阈值 $3'
      );
    }
    if (/^Plugin\s+'([^']+)'\s+not\s+found$/i.test(trimmed)) {
      return trimmed.replace(/^Plugin\s+'([^']+)'\s+not\s+found$/i, '未找到插件 "$1"');
    }
    if (/^Invalid\s+status\s+transition:\s*(.+)$/i.test(trimmed)) {
      return trimmed.replace(/^Invalid\s+status\s+transition:\s*(.+)$/i, '非法的状态流转：$1');
    }
  }
  return text;
};

export interface I18nContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  toggleLocale: () => void;
  t: (keyOrZh: string, enOrVars?: string | Record<string, string | number>) => string;
  td: (text: string | undefined | null) => string;
}

const LanguageContext = createContext<I18nContextValue | null>(null);

const formatWithLocale = (
  locale: Locale,
  keyOrZh: string,
  enOrVars?: string | Record<string, string | number>
): string => {
  if (typeof enOrVars === 'string') {
    return locale === 'zh' ? keyOrZh : enOrVars;
  }
  const template = MESSAGES[locale]?.[keyOrZh] ?? keyOrZh;
  if (enOrVars && typeof enOrVars === 'object') {
    return Object.entries(enOrVars).reduce(
      (acc, [k, v]) => acc.replace(new RegExp(`\\{${k}\\}`, 'g'), String(v)),
      template
    );
  }
  return template;
};

export const LanguageProvider: React.FC<{ children: React.ReactNode; initialLocale?: Locale }> = ({
  children,
  initialLocale,
}) => {
  const parent = useContext(LanguageContext);
  const [locale, setLocaleState] = useState<Locale>(() => initialLocale ?? getStoredLocale());

  const applyLocale = useCallback((next: Locale) => {
    try {
      message.destroy();
    } catch {
      // ignore message destroy errors
    }
    try {
      if (typeof window !== 'undefined' && window.localStorage) {
        window.localStorage.setItem(STORAGE_KEY, next);
      }
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent<Locale>(LOCALE_CHANGE_EVENT, { detail: next }));
      }
    } catch {
      // ignore storage errors
    }
    if (typeof document !== 'undefined') document.documentElement.lang = next === 'zh' ? 'zh-CN' : 'en-US';
    dayjs.locale(next === 'zh' ? 'zh-cn' : 'en');
    setLocaleState(next);
  }, []);

  const toggleLocale = useCallback(() => {
    const current = getStoredLocale();
    const next: Locale = (locale || current) === 'zh' ? 'en' : 'zh';
    applyLocale(next);
  }, [locale, applyLocale]);

  useEffect(() => {
    if (typeof document !== 'undefined') document.documentElement.lang = locale === 'zh' ? 'zh-CN' : 'en-US';
    dayjs.locale(locale === 'zh' ? 'zh-cn' : 'en');
  }, [locale]);

  useEffect(() => {
    const handler = (event: Event) => {
      const custom = event as CustomEvent<Locale>;
      if (custom.detail === 'zh' || custom.detail === 'en') {
        setLocaleState(custom.detail);
      }
    };
    window.addEventListener(LOCALE_CHANGE_EVENT, handler);
    return () => window.removeEventListener(LOCALE_CHANGE_EVENT, handler);
  }, []);

  const t = useCallback(
    (keyOrZh: string, enOrVars?: string | Record<string, string | number>) =>
      formatWithLocale(locale, keyOrZh, enOrVars),
    [locale]
  );

  const td = useCallback(
    (text: string | undefined | null) => translateDynamicText(text, locale),
    [locale]
  );

  const value = useMemo<I18nContextValue>(
    () => ({
      locale,
      setLocale: applyLocale,
      toggleLocale,
      t,
      td,
    }),
    [locale, applyLocale, toggleLocale, t, td]
  );

  if (parent && initialLocale === undefined) {
    return <>{children}</>;
  }

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
};

export const useI18n = (): I18nContextValue => {
  const ctx = useContext(LanguageContext);
  const [fallbackLocale, setFallbackLocale] = useState<Locale>(() => getStoredLocale());

  useEffect(() => {
    if (ctx) return;
    const handler = (event: Event) => {
      const custom = event as CustomEvent<Locale>;
      if (custom.detail === 'zh' || custom.detail === 'en') {
        setFallbackLocale(custom.detail);
      }
    };
    window.addEventListener(LOCALE_CHANGE_EVENT, handler);
    return () => window.removeEventListener(LOCALE_CHANGE_EVENT, handler);
  }, [ctx]);

  const setLocale = useCallback((next: Locale) => {
    try {
      message.destroy();
    } catch {
      // ignore message destroy errors
    }
    try {
      if (typeof window !== 'undefined' && window.localStorage) {
        window.localStorage.setItem(STORAGE_KEY, next);
      }
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent<Locale>(LOCALE_CHANGE_EVENT, { detail: next }));
      }
    } catch {
      // ignore storage errors
    }
    if (typeof document !== 'undefined') document.documentElement.lang = next === 'zh' ? 'zh-CN' : 'en-US';
    dayjs.locale(next === 'zh' ? 'zh-cn' : 'en');
    setFallbackLocale(next);
  }, []);

  const toggleLocale = useCallback(() => {
    const next: Locale = fallbackLocale === 'zh' ? 'en' : 'zh';
    setLocale(next);
  }, [fallbackLocale, setLocale]);

  const t = useCallback(
    (keyOrZh: string, enOrVars?: string | Record<string, string | number>) =>
      formatWithLocale(fallbackLocale, keyOrZh, enOrVars),
    [fallbackLocale]
  );

  const td = useCallback(
    (text: string | undefined | null) => translateDynamicText(text, fallbackLocale),
    [fallbackLocale]
  );

  if (ctx) {
    return ctx;
  }

  return {
    locale: fallbackLocale,
    setLocale,
    toggleLocale,
    t,
    td,
  };
};
