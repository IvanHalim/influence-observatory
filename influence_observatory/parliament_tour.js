{
  const tour = data.case_study;
  document.querySelector('.intro h1').textContent = 'UK Parliament across two platforms';
  document.querySelector('.intro p').textContent = 'Follow a bill from a research briefing to the parliamentary agenda, and inspect how institutions publish and share it.';
  $('tourSummary').textContent = tour.posts+' public posts from '+tour.accounts+' accounts, 1–11 December 2026 UTC. The sample includes both chambers, Commons committees, UK Parliament and two unofficial Library feeds. Its '+tour.observations+' observations include engagement counts, repost actions and '+tour.follows+' follows between the Bluesky accounts.';
  $('tourModel').textContent = 'Semantic comparison uses saved '+data.semantic.dimensions+'-dimensional vectors from '+data.semantic.model+' (revision '+data.semantic.revision.slice(0,12)+'). You can change the comparison method in Explore and inspect the original posts behind any match.';
  $('tourChambers').onclick = () => ObservatoryAccountDesk.openAccount(tour.chambers[0], 'compare', tour.chambers[1]);
  $('tourReposts').onclick = () => ObservatoryAccountDesk.openAccount(tour.parliament, 'observations');
  $('tourAgenda').onclick = () => ObservatoryNarrativeDesk.openGroup(tour.agenda_group);
  $('tourFrames').onclick = () => ObservatoryNarrativeDesk.openPost(tour.early_years_post);
  $('tourNarrative').onclick = () => ObservatoryNarrativeDesk.openGroup(tour.scrutiny_group);
  $('tourNear').onclick = () => {
    resetAnalysis();
    selectPair(JSON.stringify(tour.mirror_pair));
    $('analysis').scrollIntoView({block:'start'});
  };
  $('tourMirror').onclick = () => {
    resetAnalysis();
    $('signal').value = 'url';
    $('includeMaximum').checked = true;
    $('window').value = 60;
    update();
    selectPair(JSON.stringify(tour.mirror_pair));
    const index = currentEdges.find(edge=>pairKey(edge)===selectedKey).evidence.findIndex(
      event=>event.post_a===tour.briefing_post || event.post_b===tour.briefing_post);
    $('witness').selectedIndex = index;
    drawWitness();
    $('pairTitle').scrollIntoView({block:'start'});
  };
}
