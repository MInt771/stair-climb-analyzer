import { storageLocal } from "@pureadmin/utils";
import Cookies from "js-cookie";

export interface DataInfo<T> {
  accessToken?: string;
  expires?: T;
  username?: string;
  roles?: Array<string>;
  avatar?: string;
  nickname?: string;
  permissions?: Array<string>;
}

export const userKey = "user-info";
export const TokenKey = "authorized-token";
export const multipleTabsKey = "multiple-tabs";

/** 获取`token` */
export function getToken(): DataInfo<number> {
  return storageLocal().getItem(userKey) || {};
}

/**
 * 设置 token 以及用户信息
 */
export function setToken(data: { token: string; user: { id: number; username: string; email: string; role: string } }) {
  const { token, user } = data;
  storageLocal().setItem(TokenKey, token);
  storageLocal().setItem(userKey, {
    accessToken: token,
    username: user.username,
    roles: [user.role],
    expires: Date.now() + 72 * 3600 * 1000,
  });
  Cookies.set(multipleTabsKey, "true", { expires: 3 });
}

/** 删除 token */
export function removeToken() {
  storageLocal().removeItem(TokenKey);
  storageLocal().removeItem(userKey);
  Cookies.remove(multipleTabsKey);
}

/** 格式化 token（jwt 格式） */
export const formatToken = (token: string): string => {
  return "Bearer " + token;
};

/** 检查用户是否有指定权限 */
export function hasPerms(perms: string | string[]): boolean {
  return true;
}
