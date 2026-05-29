<template>
  <div>
    <div class="hero-card workbench-hero">
      <div>
        <div class="eyebrow">KWS TEST WORKFLOW</div>
        <h2>按流程完成 KWS 唤醒词测试</h2>
        <p>从左侧菜单按 ①音频文件 → ②测试用例 → ③测试计划 → ④测试执行 → ⑤测试记录 的顺序使用。平台会完成播放、录音、日志获取、关键字判定和报告归档。</p>
      </div>
      <div class="hero-actions">
        <RouterLink to="/execute" class="primary-link">进入测试执行</RouterLink>
        <RouterLink to="/audio" class="secondary-btn">先上传音频</RouterLink>
      </div>
    </div>

    <section class="dashboard-section">
      <div class="section-heading-row compact-heading">
        <div>
          <div class="eyebrow">HOW TO USE</div>
          <h2>推荐使用路径</h2>
        </div>
      </div>

      <div class="workflow-grid">
        <article v-for="step in workflowSteps" :key="step.no" class="workflow-card">
          <div class="workflow-no">{{ step.no }}</div>
          <div class="workflow-body">
            <h3>{{ step.title }}</h3>
            <p>{{ step.desc }}</p>
            <ul>
              <li v-for="item in step.items" :key="item">{{ item }}</li>
            </ul>
            <RouterLink :to="step.path" class="inline-action">{{ step.action }} →</RouterLink>
          </div>
        </article>
      </div>
    </section>

    <section class="dashboard-section">
      <div class="section-heading-row compact-heading">
        <div>
          <div class="eyebrow">KWS TEST CHAIN</div>
          <h2>当前平台测试链路</h2>
        </div>
      </div>

      <div class="chain-card">
        <div class="chain-node"><span>1</span><strong>播放 KWS 音频</strong><small>音箱 / 声卡输出</small></div>
        <div class="chain-arrow">→</div>
        <div class="chain-node"><span>2</span><strong>DUT 响应</strong><small>设备识别唤醒词</small></div>
        <div class="chain-arrow">→</div>
        <div class="chain-node"><span>3</span><strong>获取日志</strong><small>串口实时 / 导入日志</small></div>
        <div class="chain-arrow">→</div>
        <div class="chain-node"><span>4</span><strong>判定结果</strong><small>关键字 / 人工 / 仅记录</small></div>
        <div class="chain-arrow">→</div>
        <div class="chain-node"><span>5</span><strong>输出报告</strong><small>HTML / Excel / ZIP</small></div>
      </div>

      <div class="mode-guide-grid">
        <article class="mode-guide-card">
          <div class="mode-icon">⌁</div>
          <h3>串口实时日志模式</h3>
          <p>适合正式联调。平台播放音频的同时读取 DUT 串口日志，并实时做关键字判定。</p>
          <div class="mini-checklist">
            <span>需要：串口线</span>
            <span>需要：串口号和波特率</span>
            <span>推荐：用于自动 PASS / FAIL</span>
          </div>
        </article>
        <article class="mode-guide-card">
          <div class="mode-icon">⇪</div>
          <h3>导入日志模式</h3>
          <p>适合先验证判定规则，或现场暂时无法连接串口时使用。上传已有日志后直接匹配关键字。</p>
          <div class="mini-checklist">
            <span>需要：.log / .txt 文件</span>
            <span>不打开串口</span>
            <span>推荐：调试关键字规则</span>
          </div>
        </article>
      </div>
    </section>

  </div>
</template>

<script setup lang="ts">
const workflowSteps = [
  {
    no: '01',
    title: '上传 KWS 音频',
    desc: '先把要播放的唤醒词、非唤醒词、噪声场景音频放进平台。',
    items: ['建议使用 wav 文件', '文件名包含距离/角度/场景', '上传后可在用例中绑定'],
    path: '/audio',
    action: '打开音频文件'
  },
  {
    no: '02',
    title: '创建测试用例',
    desc: '每条用例定义一次播放、一次日志判定或人工确认。',
    items: ['配置距离和角度', '选择判定方式', '填写期望/失败关键字'],
    path: '/cases',
    action: '打开测试用例'
  },
  {
    no: '03',
    title: '组合测试计划',
    desc: '把多条 KWS 用例按顺序组合成一轮测试。',
    items: ['近场、侧向、远场、误唤醒', '设置执行顺序', '保存为计划版本'],
    path: '/plans',
    action: '打开测试计划'
  },
  {
    no: '04',
    title: '执行测试',
    desc: '输入 SN、距离、角度，选择串口或导入日志，然后开始执行。',
    items: ['串口实时日志模式', '导入日志模式', '按提示调整距离/角度'],
    path: '/execute',
    action: '打开测试执行'
  },
  {
    no: '05',
    title: '查看报告',
    desc: '测试完成后查看结果、日志、录音，并导出报告。',
    items: ['查看 PASS / FAIL', '下载日志和录音', '导出 HTML / Excel / ZIP'],
    path: '/runs',
    action: '打开测试记录'
  }
]

</script>
