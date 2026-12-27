export interface CompanyReviews {
	rating: number;
	count: number;
}

export interface JobCardAction {
	type: string;
	label?: string;
	job_id?: number;
}

export interface Job {
	job_id?: number;
	title?: string;
	job_title: string;
	company_name: string;
	location?: string | null;
	match_percent?: number | null;
	rank_basis?: "resume_match" | "search_relevance" | null;
	score_label?: string | null;
	requirements: string[];
	job_url: string;
	source_site: string;
	company_reviews?: CompanyReviews | null;
	paycheck?: string | null;
	actions?: JobCardAction[];
	bookmarked?: boolean;
}

export interface CatalogJobItem {
	job_id: number;
	title: string;
	job_title: string;
	company_name?: string | null;
	location?: string | null;
	paycheck?: string | null;
	source_site?: string | null;
	source: "catalog";
	description?: string;
	requirements?: string[];
}
