export interface UserDto {
    id?: number;
    userName?: string;
    password?: string;
    firstName?: string;
    lastName?: string;
    email?: string;
    role?: string;
    belt?: string;
}

export interface AuthenticatedUserDto {
    serviceToken: string;
    user: UserDto;
}

export interface LoginParamsDto {
    userName: string;
    password: string;
}

export interface ChangePasswordParamsDto {
    oldPassword: string;
    newPassword: string;
}
