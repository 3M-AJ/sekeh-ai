import { describe, expect, it } from "vitest";
import {
	buildExploreQueryParams,
	flattenExplorePages,
	parseExploreSortParam,
	parsePositiveIntParam,
} from "./exploreHelpers";
import type { ExploreJobsResponse } from "@/apps/user/features/explore/types";

describe("exploreHelpers", () => {
	it("parses sort mode safely with newest fallback", () => {
		expect(parseExploreSortParam("resume_match")).toBe("resume_match");
		expect(parseExploreSortParam("newest")).toBe("newest");
		expect(parseExploreSortParam("unknown")).toBe("newest");
		expect(parseExploreSortParam(null)).toBe("newest");
	});

	it("parses strictly positive integer query params", () => {
		expect(parsePositiveIntParam("42")).toBe(42);
		expect(parsePositiveIntParam("0")).toBeNull();
		expect(parsePositiveIntParam("-5")).toBeNull();
		expect(parsePositiveIntParam("12abc")).toBeNull();
		expect(parsePositiveIntParam("")).toBeNull();
		expect(parsePositiveIntParam(null)).toBeNull();
	});

	it("builds clean query params per sort mode", () => {
		expect(
			buildExploreQueryParams({
				sort: "newest",
				resumeId: 7,
				search: "  ",
				page: 1,
			}),
		).toEqual({
			sort: "newest",
			page: 1,
			per_page: 12,
		});

		expect(
			buildExploreQueryParams({
				sort: "resume_match",
				resumeId: 7,
				search: "  پایتون ",
				page: 2,
				perPage: 24,
			}),
		).toEqual({
			sort: "resume_match",
			resume_id: 7,
			q: "پایتون",
			page: 2,
			per_page: 24,
		});
	});

	it("flattens infinite pages while preserving rank order and deduplicating", () => {
		const page1: ExploreJobsResponse = {
			jobs: [
				{
					job_id: 10,
					job_title: "Python Dev",
					company_name: "Alpha",
					match_percent: 95,
					requirements: ["Python"],
					job_url: "https://example.com/10",
					source_site: "Jobinja",
				},
				{
					job_id: 20,
					job_title: "Backend Dev",
					company_name: "Beta",
					match_percent: 80,
					requirements: ["Flask"],
					job_url: "https://example.com/20",
					source_site: "JobVision",
				},
			],
			total: 3,
			page: 1,
			per_page: 2,
			pages: 2,
			has_more: true,
			sort: "resume_match",
			resume: { id: 1, title: "My Resume" },
			unscored_count: 0,
			degraded: false,
		};

		const page2: ExploreJobsResponse = {
			...page1,
			page: 2,
			has_more: false,
			jobs: [
				page1.jobs[1], // duplicate boundary item
				{
					job_id: 30,
					job_title: "Data Engineer",
					company_name: "Gamma",
					match_percent: 62,
					requirements: ["SQL"],
					job_url: "https://example.com/30",
					source_site: "Jobinja",
				},
			],
		};

		const flat = flattenExplorePages([page1, page2]);
		expect(flat.map((j) => j.job_id)).toEqual([10, 20, 30]);
	});
});
