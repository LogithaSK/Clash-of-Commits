import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import Budget from "./pages/Budget";
import Rewards from "./pages/Rewards";
import Quests from "./pages/Quests";
import Settings from "./pages/Settings";
import SpendBossArena from "./pages/SpendBossArena";
import SpendSenseAI from "./pages/SpendSenseAI";
import PlayerProfile from "./pages/PlayerProfile";
import Achievements from "./pages/Achievements";
import Entry from "./pages/Entry";
import CharacterCreation from "./pages/CharacterCreation";
export default function App() {
  return <BrowserRouter><Routes>
    <Route path="/" element={<Dashboard/>}/>
    <Route path="/transactions" element={<Transactions/>}/>
    <Route path="/budget" element={<Budget/>}/>
    <Route path="/rewards" element={<Rewards/>}/>
    <Route path="/quests" element={<Quests/>}/>
    <Route path="/settings" element={<Settings/>}/>
    <Route path="/boss-arena" element={<SpendBossArena/>}/>
    <Route path="/spendsense-ai" element={<SpendSenseAI/>}/>
    <Route path="/profile" element={<PlayerProfile/>}/>
    <Route path="/achievements" element={<Achievements/>}/>
    <Route path="/entry" element={<Entry/>}/>
    <Route path="/character-creation" element={<CharacterCreation/>}/>
    <Route path="*" element={<Navigate to="/" replace/>}/>
  </Routes></BrowserRouter>;
}
