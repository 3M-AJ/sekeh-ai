import { api, type ApiResponse } from "@/shared/api/client";
import type {
	ExploreJobsParams,
	ExploreJobsResponse,
} from "@/apps/user/features/explore/types";

const exploreAPI = {
	getExploreJobs: (params: ExploreJobsParams) =>
		api.get<ApiResponse<ExploreJobsResponse>>("/jobs/explore", { params }),
};

export { exploreAPI };
