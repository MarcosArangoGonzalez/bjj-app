import api from "./api";
import type {
    AuthenticatedUserDto,
    ChangePasswordParamsDto,
    LoginParamsDto,
    UserDto,
} from "./types";

export const signUp = async (data: UserDto): Promise<AuthenticatedUserDto> => {
    const res = await api.post<AuthenticatedUserDto>("/users/signUp", data);
    return res.data;
};

export const login = async (
    data: LoginParamsDto
): Promise<AuthenticatedUserDto> => {
    const res = await api.post<AuthenticatedUserDto>("/users/login", data);
    return res.data;
};

export const loginFromServiceToken =
    async (): Promise<AuthenticatedUserDto> => {
        const res = await api.post<AuthenticatedUserDto>(
            "/users/loginFromServiceToken"
        );
        return res.data;
    };

export const updateProfile = async (
    id: number,
    data: UserDto
): Promise<UserDto> => {
    const res = await api.put<UserDto>(`/users/${id}`, data);
    return res.data;
};

export const changePassword = async (
    id: number,
    data: ChangePasswordParamsDto
): Promise<void> => {
    await api.post(`/users/${id}/changePassword`, data);
};
