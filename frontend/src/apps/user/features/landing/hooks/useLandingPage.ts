import { useNavigate } from "react-router";

// Services
import { landingAPI } from "@/apps/user/features/landing/service/landingService";

// Hooks
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

// Utils
import { checkTokens } from "@/shared/lib/authTokens";

export function useLandingPage() {
	const navigate = useNavigate();
	const { data } = useCustomQuery(landingAPI.getLanding, {
		queryKey: ["landing-data"],
		suppressErrorToast: true,
	});

	const landingContent = data?.data;

	const handleDirectPage = () => {
		if (checkTokens()) navigate("/chats");
		else navigate("/auth/login");
	};

	return {
		landingContent,
		handleDirectPage,
	};
}
