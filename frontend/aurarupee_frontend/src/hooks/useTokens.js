import { useEffect, useState } from "react";
import { getDashboard } from "../services/api";
export default function useTokens() {
  const [tokens,setTokens]=useState(0);
  useEffect(()=>{getDashboard().then(d=>setTokens(d?.player?.tokens??0));},[]);
  return tokens;
}
