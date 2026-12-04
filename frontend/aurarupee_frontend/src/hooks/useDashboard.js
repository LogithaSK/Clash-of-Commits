import { useEffect, useState } from "react";
import { getDashboard } from "../services/api";
export default function useDashboard() {
  const [data,setData]=useState(null), [error,setError]=useState("");
  useEffect(()=>{getDashboard().then(setData).catch(e=>setError(e.message));},[]);
  return {data,error,loading:!data&&!error};
}
