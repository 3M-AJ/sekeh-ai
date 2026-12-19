import { useEffect } from "react";
import { profileAPI } from "@/apps/user/features/profile/service/profileService";
import useProfile from "@/apps/user/features/profile/store/profileStore";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { checkTokens } from "@/shared/lib/authTokens";

export function useSyncProfile() {
	const { profile, setProfile } = useProfile();
	const hasTokens = checkTokens();

	const { data, isPending } = useCustomQuery(profileAPI.getProfile, {
		queryKey: ["profileInfo"],
		enabled: hasTokens && !profile,
		suppressErrorToast: true,
	});

	useEffect(() => {
		if (data?.data?.user) {
			setProfile(data.data.user);
		}
	}, [data?.data?.user, setProfile]);

	return {
		profile: profile ?? data?.data?.user ?? null,
		isPending: hasTokens && !profile && isPending,
	};
}
