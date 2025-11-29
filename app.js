// Campaign data
const campaignData = {
  campaign_overview: {
    campaign_id: "CAMP_INTEL_001",
    campaign_name: "Maternal Health Awareness - Gaya District",
    start_date: "2025-11-25",
    end_date: "2025-12-09",
    current_day: 5,
    total_days: 15,
    campaign_status: "On Track",
    progress_percent: 65
  },
  forecast_data: [
    { day: 1, date: "2025-11-25", actual: 50, forecasted: null },
    { day: 2, date: "2025-11-26", actual: 95, forecasted: null },
    { day: 3, date: "2025-11-27", actual: 150, forecasted: null },
    { day: 4, date: "2025-11-28", actual: 210, forecasted: null },
    { day: 5, date: "2025-11-29", actual: 325, forecasted: null },
    { day: 6, date: "2025-11-30", actual: null, forecasted: 360 },
    { day: 7, date: "2025-12-01", actual: null, forecasted: 375 },
    { day: 8, date: "2025-12-02", actual: null, forecasted: 388 },
    { day: 9, date: "2025-12-03", actual: null, forecasted: 400 },
    { day: 10, date: "2025-12-04", actual: null, forecasted: 408 },
    { day: 11, date: "2025-12-05", actual: null, forecasted: 415 },
    { day: 12, date: "2025-12-06", actual: null, forecasted: 418 },
    { day: 13, date: "2025-12-07", actual: null, forecasted: 420 },
    { day: 14, date: "2025-12-08", actual: null, forecasted: 420 },
    { day: 15, date: "2025-12-09", actual: null, forecasted: 420 }
  ],
  kpi_metrics: [
    {
      kpi_name: "Coverage Rate",
      current_value: 65,
      target_value: 80,
      unit: "%",
      variance: -15,
      trend: "down",
      status: "amber",
      insight: "Coverage is 15% below target. Recommend accelerating awareness activities."
    },
    {
      kpi_name: "Task Completion",
      current_value: 67,
      target_value: 90,
      unit: "%",
      variance: -23,
      trend: "down",
      status: "red",
      insight: "Task completion significantly behind target. Increase task capacity or extend timeline."
    },
    {
      kpi_name: "ASHA Engagement",
      current_value: 92,
      target_value: 85,
      unit: "%",
      variance: 7,
      trend: "up",
      status: "green",
      insight: "ASHA workers are highly engaged, maintaining 92% activity rate."
    },
    {
      kpi_name: "Beneficiary Satisfaction",
      current_value: 4.2,
      target_value: 4.0,
      unit: "/5",
      variance: 0.2,
      trend: "flat",
      status: "green",
      insight: "Beneficiary satisfaction exceeding expectations. Quality of services is good."
    }
  ],
  predictive_insights: [
    {
      insight_id: "INSIGHT_001",
      type: "Alert",
      severity: "High",
      confidence: 0.92,
      message: "Wazirganj block will miss target by 12% at current pace. Recommend: Increase ASHA team by 2 and extend campaign by 3 days.",
      recommendation: "Reallocate resources from Gaya block to Wazirganj"
    },
    {
      insight_id: "INSIGHT_002",
      type: "Trend",
      severity: "Medium",
      confidence: 0.85,
      message: "Task completion dropped 5% yesterday. Likely due to weekend effect. Expected to recover Monday.",
      recommendation: "No immediate action needed. Monitor recovery."
    },
    {
      insight_id: "INSIGHT_003",
      type: "Opportunity",
      severity: "Low",
      confidence: 0.78,
      message: "Gaya block showing 18% higher performance than average. Replicate their approach in Tikari block.",
      recommendation: "Share Gaya block's best practices with Tikari BPM"
    }
  ],
  block_performance: [
    {
      block_name: "Gaya",
      coverage_percent: 72,
      task_completion_percent: 70,
      asha_engagement_percent: 95,
      beneficiaries_reached: 180,
      status: "green"
    },
    {
      block_name: "Wazirganj",
      coverage_percent: 55,
      task_completion_percent: 48,
      asha_engagement_percent: 75,
      beneficiaries_reached: 85,
      status: "red"
    },
    {
      block_name: "Tikari",
      coverage_percent: 68,
      task_completion_percent: 65,
      asha_engagement_percent: 88,
      beneficiaries_reached: 60,
      status: "amber"
    }
  ]
};

let forecastChart = null;

// Initialize dashboard
function initDashboard() {
  renderKPIs();
  renderForecastChart();
  renderBlockPerformance();
  renderInsights();
  setupEventListeners();
}

// Render KPI cards
function renderKPIs() {
  const kpiGrid = document.getElementById('kpiGrid');
  kpiGrid.innerHTML = '';

  campaignData.kpi_metrics.forEach(kpi => {
    const trendArrow = getTrendArrow(kpi.trend);
    const varianceClass = kpi.variance >= 0 ? 'variance-positive' : 'variance-negative';
    const variancePrefix = kpi.variance >= 0 ? '+' : '';

    const kpiCard = document.createElement('div');
    kpiCard.className = 'kpi-card';
    kpiCard.innerHTML = `
      <div class="kpi-card-header">
        <div class="kpi-name">${kpi.kpi_name}</div>
        <div class="kpi-trend trend-${kpi.trend}">
          <span class="trend-arrow">${trendArrow}</span>
        </div>
      </div>
      <div class="kpi-value">${kpi.current_value}${kpi.unit}</div>
      <div class="kpi-target">Target: ${kpi.target_value}${kpi.unit}</div>
      <div class="kpi-variance ${varianceClass}">
        ${variancePrefix}${kpi.variance}${kpi.unit}
      </div>
    `;
    kpiGrid.appendChild(kpiCard);
  });
}

// Get trend arrow
function getTrendArrow(trend) {
  const arrows = {
    up: '↑',
    down: '↓',
    flat: '→'
  };
  return arrows[trend] || '→';
}

// Render forecast chart
function renderForecastChart() {
  const ctx = document.getElementById('forecastChart').getContext('2d');

  const labels = campaignData.forecast_data.map(d => `Day ${d.day}`);
  const actualData = campaignData.forecast_data.map(d => d.actual);
  const forecastedData = campaignData.forecast_data.map(d => d.forecasted);
  const targetData = new Array(15).fill(500);

  if (forecastChart) {
    forecastChart.destroy();
  }

  forecastChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Actual Progress',
          data: actualData,
          borderColor: '#21808D',
          backgroundColor: 'rgba(33, 128, 141, 0.1)',
          borderWidth: 3,
          tension: 0.4,
          fill: true,
          pointRadius: 5,
          pointBackgroundColor: '#21808D'
        },
        {
          label: 'Forecasted',
          data: forecastedData,
          borderColor: '#32B8C6',
          backgroundColor: 'transparent',
          borderWidth: 2,
          borderDash: [5, 5],
          tension: 0.4,
          pointRadius: 3,
          pointBackgroundColor: '#32B8C6'
        },
        {
          label: 'Target',
          data: targetData,
          borderColor: '#A84B2F',
          backgroundColor: 'transparent',
          borderWidth: 2,
          borderDash: [10, 5],
          tension: 0,
          pointRadius: 0
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: true,
          position: 'bottom',
          labels: {
            usePointStyle: true,
            padding: 15,
            font: {
              size: 12
            }
          }
        },
        tooltip: {
          mode: 'index',
          intersect: false,
          backgroundColor: 'rgba(31, 33, 33, 0.95)',
          titleColor: '#f5f5f5',
          bodyColor: '#f5f5f5',
          padding: 12,
          cornerRadius: 8
        }
      },
      scales: {
        y: {
          beginAtZero: true,
          max: 550,
          ticks: {
            callback: function(value) {
              return value;
            }
          },
          grid: {
            color: 'rgba(94, 82, 64, 0.1)'
          }
        },
        x: {
          grid: {
            display: false
          }
        }
      },
      interaction: {
        mode: 'nearest',
        axis: 'x',
        intersect: false
      }
    }
  });
}

// Render block performance
function renderBlockPerformance() {
  const heatmapContainer = document.getElementById('heatmapContainer');
  const rankingTableBody = document.getElementById('rankingTableBody');

  heatmapContainer.innerHTML = '';
  rankingTableBody.innerHTML = '';

  // Sort blocks by coverage
  const sortedBlocks = [...campaignData.block_performance].sort(
    (a, b) => b.coverage_percent - a.coverage_percent
  );

  // Render heatmap
  campaignData.block_performance.forEach(block => {
    const heatmapItem = document.createElement('div');
    heatmapItem.className = `heatmap-item heatmap-item--${block.status}`;
    heatmapItem.innerHTML = `
      <span class="heatmap-name">${block.block_name}</span>
      <span class="heatmap-value">${block.coverage_percent}%</span>
    `;
    heatmapItem.addEventListener('click', () => {
      alert(`Drilling down into ${block.block_name} block details...\n\nCoverage: ${block.coverage_percent}%\nTasks: ${block.task_completion_percent}%\nASHA Engagement: ${block.asha_engagement_percent}%\nBeneficiaries: ${block.beneficiaries_reached}`);
    });
    heatmapContainer.appendChild(heatmapItem);
  });

  // Render ranking table
  sortedBlocks.forEach((block, index) => {
    const row = document.createElement('tr');
    row.innerHTML = `
      <td><span class="rank-badge">${index + 1}</span></td>
      <td><strong>${block.block_name}</strong></td>
      <td>${block.coverage_percent}%</td>
      <td>${block.task_completion_percent}%</td>
      <td>${block.asha_engagement_percent}%</td>
    `;
    rankingTableBody.appendChild(row);
  });
}

// Render insights
function renderInsights() {
  const insightsList = document.getElementById('insightsList');
  insightsList.innerHTML = '';

  campaignData.predictive_insights.forEach(insight => {
    const insightItem = document.createElement('div');
    insightItem.className = 'insight-item';
    
    const iconClass = insight.type.toLowerCase();
    const confidencePercent = Math.round(insight.confidence * 100);

    insightItem.innerHTML = `
      <div class="insight-header">
        <div class="insight-type">
          <div class="insight-icon insight-icon--${iconClass}">
            ${getInsightIcon(insight.type)}
          </div>
          <span class="insight-label">${insight.type}</span>
        </div>
        <span class="insight-confidence">${confidencePercent}% confidence</span>
      </div>
      <div class="insight-message">${insight.message}</div>
      <div class="insight-recommendation">
        <strong>Recommendation:</strong> ${insight.recommendation}
      </div>
    `;
    insightsList.appendChild(insightItem);
  });
}

// Get insight icon
function getInsightIcon(type) {
  const icons = {
    'Alert': '!',
    'Trend': '→',
    'Opportunity': '★'
  };
  return icons[type] || 'i';
}

// Setup event listeners
function setupEventListeners() {
  // Campaign selector
  const campaignSelector = document.getElementById('campaignSelector');
  campaignSelector.addEventListener('change', function() {
    alert(`Switching to campaign: ${this.options[this.selectedIndex].text}`);
  });

  // Comparison toggle
  const comparisonToggle = document.getElementById('comparisonToggle');
  const comparisonPanel = document.getElementById('comparisonPanel');
  
  comparisonToggle.addEventListener('change', function() {
    if (this.checked) {
      comparisonPanel.style.display = 'block';
      setTimeout(() => {
        comparisonPanel.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 100);
    } else {
      comparisonPanel.style.display = 'none';
    }
  });

  // Export button
  const exportBtn = document.getElementById('exportBtn');
  exportBtn.addEventListener('click', function() {
    alert('Exporting analytics report...\n\nFormat: PDF\nIncludes: All charts, KPIs, insights, and recommendations\nFilename: Campaign_Intelligence_Report_2025-11-29.pdf');
  });
}

// Initialize dashboard when DOM is loaded
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initDashboard);
} else {
  initDashboard();
}