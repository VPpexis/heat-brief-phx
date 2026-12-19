export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="wrap site-header__inner">
        <a className="brand" href="#top">
          Heat Brief PHX
        </a>
        <nav className="site-nav" aria-label="Brief sections">
          <a href="#map">Map</a>
          <a href="#sites">Sites</a>
          <a href="#zones">Heat Zones</a>
          <a href="#why-aoi">Why this AOI</a>
          <a href="#heat-intelligence-report">Heat Intelligence Report</a>
          <a href="#method">Method</a>
        </nav>
        <a className="header-print" href="/brief/">
          Printable brief
        </a>
      </div>
    </header>
  );
}
