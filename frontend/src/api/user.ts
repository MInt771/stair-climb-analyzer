import type { AxiosRequestConfig } from "axios";
import { http } from "@/utils/http";

export type UserResult = {
  success: boolean;
  data: {
    token: string;
    user: {
      id: number;
      username: string;
      email: string;
      role: string;
    };
  };
};

/** 登录 */
export const getLogin = (data?: object) => {
  return http.request<UserResult>("post", "/api/auth/login", { data });
};

/** 注册 */
export const getRegister = (data?: object) => {
  return http.request<UserResult>("post", "/api/auth/register", { data });
};
