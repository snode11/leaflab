import {createContext,useContext,useState,useSyncExternalStore,type ReactNode} from 'react';
import {ResultPresentationStore} from './presentation';
const Context=createContext<ResultPresentationStore|null>(null);
export function ResultPresentationProvider({store,children}:{store:ResultPresentationStore;children:ReactNode}){return <Context.Provider value={store}>{children}</Context.Provider>;}
/** An isolated local fallback keeps existing component SSR/tests independent. */
export function useResultPresentation(){
 const provided=useContext(Context),[local]=useState(()=>new ResultPresentationStore()),store=provided||local;
 const state=useSyncExternalStore(store.subscribe,store.getSnapshot,store.getSnapshot);return {store,state};
}
