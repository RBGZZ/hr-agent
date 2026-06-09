# Test Data Fixtures

## ADDED Requirements

### Requirement: 候选人画像全字段支持

系统 SHALL 提供至少 16 份结构化候选人画像，每份包含以下全部字段：
基础信息（name, age, gender, location, current_status）、教育经历（school, degree, major, start_year, end_year, gpa）、工作经历（company, title, start_date, end_date, description, achievements, team_size, tech_stack）、技能标签（name, level, years）、资格证书（name, issuing_org, year, expiry）、语言能力（language, proficiency）、项目经历（name, role, duration, description, tech_stack, highlights）、薪资信息（current_monthly, expected_monthly_min, expected_monthly_max）、其他（work_preference, availability, notes）。

#### Scenario: 加载资深工程师画像
- **WHEN** 加载 resume_01
- **THEN** basic.name SHALL 为 "张三"，education[0].school SHALL 为 "清华大学"，skills 中 SHALL 包含 {name: "Java", level: "精通"}，certifications SHALL 至少包含 1 条

#### Scenario: 加载应届毕业生画像
- **WHEN** 加载 resume_05
- **THEN** experience SHALL 为空或 experience[0].years 为应届，education SHALL 非空，expected_salary SHALL 低于资深画像

#### Scenario: 加载频繁跳槽画像
- **WHEN** 加载 resume_09
- **THEN** experience.length SHALL ≥ 4，每段工作 duration SHALL ≤ 2 年

### Requirement: JD 岗位描述全字段支持

系统 SHALL 提供至少 16 份结构化 JD，包含：title, department, location, requirements（education, experience_years_min, must_have_skills, nice_to_have_skills）, salary_range, benefits, description, team_description, interview_process。

#### Scenario: 加载高级岗位 JD
- **WHEN** 加载 jd_01
- **THEN** requirements.experience_years_min SHALL ≥ 5，salary_range.max SHALL ≥ 30000，interview_process SHALL 包含至少 3 轮

#### Scenario: 加载初级岗位 JD
- **WHEN** 加载 jd_02
- **THEN** requirements.experience_years_min SHALL ≤ 2，salary_range.max SHALL ≤ 25000

### Requirement: 简历-JD 交叉评分数据集

系统 SHALL 提供至少 30 对 (resume, jd) 交叉组合，覆盖高匹配（≥80）、中匹配（60-79）、低匹配（40-59）、不匹配（<40）四个区间，每区间至少 6 对。

#### Scenario: 高匹配组合验证
- **WHEN** 使用 resume_01 (资深Java) × jd_01 (高级Java) 调用 match_jd
- **THEN** match_score SHALL ≥ 80

#### Scenario: 不匹配组合验证
- **WHEN** 使用 resume_03 (金融转行) × jd_16 (C++系统开发) 调用 match_jd
- **THEN** match_score SHALL ≤ 40

### Requirement: YAML 数据格式一致性

所有画像和 JD SHALL 使用统一 YAML Schema，同名字段类型一致。dates 使用 YYYY-MM 格式，skills.level 限定为 精通/熟练/了解，languages.proficiency 限定为 母语/流利/读写/基础。

#### Scenario: Schema 验证通过
- **WHEN** 使用 YAML Schema validator 对所有 32 份数据文件
- **THEN** 所有文件 SHALL 通过验证，无缺失必填字段
