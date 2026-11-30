import { useEffect } from "react";

// Services
import { profileAPI } from "@/apps/user/features/profile/service/profileService";

// Hooks
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import useProfile from "@/apps/user/features/profile/store/profileStore";

export function useProfilePage() {
	const { profile, setProfile } = useProfile();

	const { data, refetch, isPending } = useCustomQuery(profileAPI.getProfile, {
		queryKey: ["prfoileInfo"],
		suppressErrorToast: true,
	});

	useEffect(() => {
		if (data?.data) {
			setProfile(data.data.user);
		}
	}, [data?.data, setProfile]);

	const showSkeleton = isPending && !profile;

	return {
		profile,
		refetch,
		showSkeleton,
	};
}
