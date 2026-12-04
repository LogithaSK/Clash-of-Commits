import { useEffect, useState } from "react";
import { getQuests } from "../services/api";
export default function useQuests() {
  const [data,setData]=useState(null), [error,setError]=useState("");
  useEffect(()=>{getQuests().then(setData).catch(e=>setError(e.message));},[]);
  return {data,error,loading:!data&&!error};
}
