export type DataStatus =
	| "complete"
	| "confirmed"
	| "partial"
	| "missing"
	| "ambiguous"
	| "conflicting"
	| "inferred"
	| "unverified"
	| "rejected";

export interface Evidence {
	source_text: string;
	source_start: number | null;
	source_end: number | null;
	evidence_type: string;
}

export interface SectionBase {
	status: DataStatus;
	source_text: string | null;
	confidence: number | null;
	evidence: Evidence[];
}

export interface RawDate {
	raw_value: string;
	normalized_value: string | null;
	precision: string;
	calendar: string;
	is_approximate: boolean;
}

export interface PersonalInfo extends SectionBase {
	first_name: string | null;
	last_name: string | null;
	full_name: string | null;
	birth_date: string | null;
	birth_date_raw: RawDate | null;
	gender: string | null;
}

export interface ContactInfo extends SectionBase {
	email: string | null;
	phone: string | null;
	city: string | null;
	country: string | null;
	linkedin: string | null;
	github: string | null;
	website: string | null;
}

export interface WorkExperience extends SectionBase {
	company_name: string | null;
	job_title: string | null;
	duration: string | null;
	start_date: string | null;
	end_date: string | null;
	start_date_raw: RawDate | null;
	end_date_raw: RawDate | null;
	is_current: boolean;
	description: string | null;
	key_responsibilities: string[];
	achievements: string[];
}

export interface Internship extends SectionBase {
	role: string | null;
	company_name: string | null;
	duration: string | null;
	responsibilities: string[];
	key_learnings: string[];
}

export interface Education extends SectionBase {
	institution_name: string | null;
	degree: string | null;
	field_of_study: string | null;
	start_date: string | null;
	end_date: string | null;
	start_date_raw: RawDate | null;
	end_date_raw: RawDate | null;
	relevant_courses: string[];
	academic_projects: string[];
	achievements: string[];
}

export interface Skill extends SectionBase {
	name: string;
	level: string | null;
}

export interface LanguageSkill extends SectionBase {
	name: string;
	level: string | null;
}

export interface Project extends SectionBase {
	name: string;
	description: string | null;
	role: string | null;
	problem_statement: string | null;
	tech_stack: string[];
	key_features: string[];
	outcomes: string[];
	url: string | null;
	start_date: string | null;
	end_date: string | null;
	start_date_raw: RawDate | null;
	end_date_raw: RawDate | null;
}

export interface Certificate extends SectionBase {
	name: string;
	issuer: string | null;
	issue_date: string | null;
	url: string | null;
}

export interface ResumeSchema {
	personal_info: PersonalInfo;
	contact_info: ContactInfo;
	professional_summary: string | null;
	key_strengths: string[];
	career_objective: string | null;
	work_experiences: WorkExperience[];
	internships: Internship[];
	educations: Education[];
	skills: Skill[];
	tools_platforms: string[];
	languages: LanguageSkill[];
	projects: Project[];
	other_projects: Project[];
	certificates: Certificate[];
	interests: string[];
}

export interface GapNodeInfo {
	label: string;
	weight: number;
	score: number;
	filled_fields: number;
	total_fields: number;
	missing_fields: string[];
}

export interface CoverageGraph {
	nodes: Record<string, GapNodeInfo>;
	weights: Record<string, number>;
	weighted_score: number;
	structure?: Record<string, unknown>;
}

export interface GapAnalysis {
	coverage_score: number;
	is_valid: boolean;
	deficiencies: string[];
	deficiency_codes: string[];
	suggestions: string[];
	graph?: CoverageGraph;
}

export type QuestionPriority = "high" | "medium" | "low";

export interface CurrentQuestion {
	text: string;
	priority: QuestionPriority;
	source_deficiency: string;
	question_code: string | null;
}

export interface QuestionHistoryItem {
	text: string;
	question_text: string;
	question_code: string | null;
	priority?: QuestionPriority;
	source_deficiency?: string | null;
	answered: boolean;
	answer?: string | null;
}

export interface ChatTurnMessage {
	role: "user" | "assistant";
	content: string;
}

export type SessionStatus = "collecting" | "completed" | "finalized";

export interface ResumeBuilderSessionData {
	session_id: string;
	status: SessionStatus;
	is_complete: boolean;
	version: number;
	raw_text: string;
	normalized_text: string;
	structured_data: ResumeSchema;
	gaps: GapAnalysis;
	deficiencies: string[];
	coverage_score: number;
	coverage_graph: CoverageGraph | null;
	current_question: CurrentQuestion | null;
	next_question: string | null;
	qa_history: QuestionHistoryItem[];
	messages: ChatTurnMessage[];
	question_count: number;
	max_questions: number;
	resume_id: number | null;
	rendered_preview: string;
	created_at: string | null;
	updated_at: string | null;
	expires_at: string | null;
}

export interface CreateSessionPayload {
	raw_text?: string;
	resume_id?: number;
}

export interface SubmitAnswerPayload {
	answer: string;
}

export interface FinalizeSessionPayload {
	title?: string;
}

export interface SavedResumeSummary {
	id: number;
	title: string;
	content?: string;
	created_at: string;
	updated_at: string;
}

export interface FinalizeSessionData {
	resume: {
		id: number;
		title: string;
		content: string;
		created_at: string | null;
		updated_at: string | null;
	};
	session: ResumeBuilderSessionData;
}

export interface ExportJsonPayload {
	session_id: string;
	resume: ResumeSchema;
	analysis: GapAnalysis;
	graph?: CoverageGraph;
	rendered_text: string;
}
