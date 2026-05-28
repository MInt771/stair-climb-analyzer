import { defineStore } from "pinia";
import { store, router, resetRouter, routerArrays, storageLocal } from "../utils";
import { type UserResult, getLogin } from "@/api/user";
import { useMultiTagsStoreHook } from "./multiTags";
import { type DataInfo, setToken, removeToken, userKey } from "@/utils/auth";

export const useUserStore = defineStore("pure-user", {
  state: () => ({
    username: storageLocal().getItem<DataInfo<number>>(userKey)?.username ?? "",
    roles: storageLocal().getItem<DataInfo<number>>(userKey)?.roles ?? [],
    avatar: storageLocal().getItem<DataInfo<number>>(userKey)?.avatar ?? "",
    nickname: storageLocal().getItem<DataInfo<number>>(userKey)?.nickname ?? "",
    permissions: storageLocal().getItem<DataInfo<number>>(userKey)?.permissions ?? [],
  }),
  actions: {
    SET_USERNAME(username: string) {
      this.username = username;
    },
    SET_ROLES(roles: Array<string>) {
      this.roles = roles;
    },
    /** Login */
    async loginByUsername(data: { username: string; password: string }) {
      return new Promise<UserResult>((resolve, reject) => {
        getLogin(data)
          .then((res: any) => {
            if (res?.token) {
              setToken(res);
              this.SET_USERNAME(res.user.username);
              this.SET_ROLES([res.user.role]);
            }
            resolve({ success: true, data: res } as UserResult);
          })
          .catch(error => {
            reject(error);
          });
      });
    },
    /** Logout */
    logOut() {
      this.username = "";
      this.roles = [];
      removeToken();
      useMultiTagsStoreHook().handleTags("equal", [...routerArrays]);
      resetRouter();
      router.push("/login");
    },
  }
});

export function useUserStoreHook() {
  return useUserStore(store);
}
