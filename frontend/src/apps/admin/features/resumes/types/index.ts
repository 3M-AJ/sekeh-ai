export interface AdminResume {
	id: number;
	user_id: number;
	title: string;
	content_preview: string;
	content_length: number;
	created_at: string;
	updated_at: string;
	user: {
		user_id: number;
		username: string;
		full_name: string | null;
		phone_number: string | null;
	};
}

export interface AdminResumesResponse {
	resumes: AdminResume[];
	total: number;
	page: number;
	pages: number;
}

export interface AdminResumeDetail extends AdminResume {
	content: string;
}
