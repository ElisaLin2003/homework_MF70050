export type Lang = "zh" | "en";

export type Internship = {
  period: string;
  org: string;
  role: string;
  summary: string;
};

export type SkillGroup = {
  label: string;
  items: string[];
};

export type Copy = {
  langLabel: string;
  otherLang: string;
  name: string;
  nameSecondary: string;
  gender: string;
  ageLabel: (age: number) => string;
  emailLabel: string;
  email: string;
  educationTitle: string;
  education: { school: string; period: string }[];
  bioTitle: string;
  bio: string[];
  cards: {
    courses: { title: string; items: string[] };
    skills: { title: string; groups: SkillGroup[] };
    internships: { title: string; items: Internship[] };
    certificates: { title: string; items: string[] };
    mbti: { title: string; mix: { type: string; percent: number }[]; timeLabel: (percent: number) => string };
    interests: { title: string; items: string[] };
  };
  footer: string;
};

export const copy: Record<Lang, Copy> = {
  zh: {
    langLabel: "中文",
    otherLang: "EN",
    name: "林佳旻",
    nameSecondary: "Jiamin Lin",
    gender: "女",
    ageLabel: (age) => `${age} 岁`,
    emailLabel: "邮箱",
    email: "26210680422@m.fudan.edu.cn",
    educationTitle: "教育经历",
    education: [
      {
        school: "复旦大学经济学院 · 经济学 · 本科",
        period: "2022.09 – 2026.07",
      },
      {
        school: "复旦大学经济学院 · 数字经济 · 硕士研究生",
        period: "2026.09 – 2028.06",
      },
    ],
    bioTitle: "个人简介",
    bio: [
      "林佳旻，复旦大学2022级经济学本科生、2026级数字经济硕士研究生。",
      "目前处于存活状态，可喜可贺，并希望继续保持存活状态。",
    ],
    cards: {
      courses: {
        title: "主修课程",
        items: [
          "人工智能与数据分析",
          "机器学习与金融建模",
          "金融科技",
          "区块链和数字货币",
          "数量分析软件应用",
        ],
      },
      skills: {
        title: "专业技能",
        groups: [
          {
            label: "编程",
            items: ["Python（Polars、pandas）", "C/C++ 基础"],
          },
          {
            label: "数据",
            items: ["米筐 rqdatac", "Wind"],
          },
          {
            label: "工具",
            items: ["Cursor", "Claude Code", "Vibe Coding"],
          },
          {
            label: "方法",
            items: ["计量经济学", "概率统计", "时间序列", "随机过程"],
          },
        ],
      },
      internships: {
        title: "实习经历",
        items: [
          {
            period: "2026.08 – 至今",
            org: "衍盛私募证券投资基金",
            role: "量化研究",
            summary: "中高频期货CTA因子挖掘与多因子组合",
          },
          {
            period: "2025.10 – 2026.07",
            org: "积优私募基金",
            role: "量化研究",
            summary:
              "端到端机器学习因子挖掘流程构建；跨品种套利策略设计",
          },
          {
            period: "2025.06 – 2025.09",
            org: "德勤管理咨询",
            role: "数智工程",
            summary: "阿斯利康支付系统升级需求调研与流程设计",
          },
          {
            period: "2024.07 – 2024.11",
            org: "奇瑞捷豹路虎",
            role: "数据分析（IMSS）",
            summary: "设计与实现多数据源自动清洗、计算与报表生成程序",
          },
          {
            period: "2024.04 – 2024.07",
            org: "中信证券研究部",
            role: "新材料组",
            summary: "独立撰写科创板公司深度报告",
          },
        ],
      },
      certificates: {
        title: "证书",
        items: ["英语四级 / 六级", "上海中级口译", "钢琴十级", "长笛八级"],
      },
      mbti: {
        title: "MBTI",
        mix: [
          { type: "ENTJ", percent: 60 },
          { type: "ENTP", percent: 20 },
          { type: "INTJ", percent: 15 },
          { type: "INTP", percent: 5 },
        ],
        timeLabel: (percent) => `${percent}% 的时间`,
      },
      interests: {
        title: "兴趣爱好",
        items: ["钢琴", "长笛", "逛街", "化妆", "明日方舟"],
      },
    },
    footer: "林佳旻",
  },
  en: {
    langLabel: "EN",
    otherLang: "中文",
    name: "Jiamin Lin",
    nameSecondary: "林佳旻",
    gender: "Female",
    ageLabel: (age) => `${age} years old`,
    emailLabel: "Email",
    email: "26210680422@m.fudan.edu.cn",
    educationTitle: "Education",
    education: [
      {
        school: "B.A. in Economics, School of Economics, Fudan University",
        period: "2022.09 – 2026.07",
      },
      {
        school:
          "Master's in Digital Economy, School of Economics, Fudan University",
        period: "2026.09 – 2028.06",
      },
    ],
    bioTitle: "About",
    bio: [
      "Jiamin Lin, B.A. in Economics (Class of 2022) and Master's Student in Digital Economy (Class of 2026), Fudan\u00A0University.",
      "Currently alive — a fact worth celebrating — and intends to keep it that way.",
    ],
    cards: {
      courses: {
        title: "Coursework",
        items: [
          "AI and Data Analysis",
          "Machine Learning and Financial Modeling",
          "FinTech",
          "Blockchain and Digital Currencies",
          "Quantitative Analysis Software Applications",
        ],
      },
      skills: {
        title: "Skills",
        groups: [
          {
            label: "Programming",
            items: ["Python (Polars, pandas)", "Basic C/C++"],
          },
          {
            label: "Data",
            items: ["rqdatac", "Wind"],
          },
          {
            label: "Tools",
            items: ["Cursor", "Claude Code", "Vibe Coding"],
          },
          {
            label: "Methods",
            items: [
              "Econometrics",
              "Probability & statistics",
              "Time series",
              "Stochastic processes",
            ],
          },
        ],
      },
      internships: {
        title: "Internships",
        items: [
          {
            period: "Aug 2026 – Present",
            org: "Derivatives China",
            role: "Quantitative Research",
            summary:
              "Mid-to-high frequency futures CTA factor mining and multi-factor combination",
          },
          {
            period: "Oct 2025 – Jul 2026",
            org: "Jiyou Private Fund",
            role: "Quantitative Research",
            summary:
              "End-to-end machine learning factor mining pipeline; cross-product arbitrage strategy design",
          },
          {
            period: "Jun 2025 – Sep 2025",
            org: "Deloitte",
            role: "Digital Engineering",
            summary:
              "AstraZeneca payment system upgrade: requirements research and process design",
          },
          {
            period: "Jul 2024 – Nov 2024",
            org: "Chery Jaguar Land Rover",
            role: "Data Analytics (IMSS)",
            summary:
              "Designed and implemented automated cleaning, computation, and reporting across multiple data sources",
          },
          {
            period: "Apr 2024 – Jul 2024",
            org: "CITIC Securities Research Department",
            role: "Advanced Materials",
            summary:
              "Independent in-depth research reports on STAR Market companies",
          },
        ],
      },
      certificates: {
        title: "Certificates",
        items: [
          "CET-4 / CET-6",
          "Shanghai Intermediate Interpretation",
          "Piano Grade 10",
          "Flute Grade 8",
        ],
      },
      mbti: {
        title: "MBTI",
        mix: [
          { type: "ENTJ", percent: 60 },
          { type: "ENTP", percent: 20 },
          { type: "INTJ", percent: 15 },
          { type: "INTP", percent: 5 },
        ],
        timeLabel: (percent) => `${percent}% of the time`,
      },
      interests: {
        title: "Interests",
        items: ["Piano", "Flute", "Shopping", "Makeup", "Arknights"],
      },
    },
    footer: "Jiamin Lin",
  },
};
