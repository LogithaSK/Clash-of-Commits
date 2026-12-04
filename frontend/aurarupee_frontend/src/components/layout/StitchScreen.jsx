import React from "react";
/** Preservation-first wrapper for an original Google Stitch HTML export. */
export default function StitchScreen({ file, title }) {
  return <iframe className="stitch-screen" src={`/stitch/${file}.html`} title={title} loading="eager" />;
}
