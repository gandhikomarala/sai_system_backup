export function auditNetworkPolicies(inventory, policies, expectations) {
  

  const standardizedPolicies = policies.filter(p => {
    return p.kind === "NetworkPolicy" || (p.metadata && p.metadata.namespace);
  });

  
  const inventoryIndex = {
    pods: inventory.pods || [],
    externals: inventory.externals || null // Will be null, causing lookup failures
  };

  const results = expectations.map(expectation => {
   
    const targetNamespace = (expectation.namespace || "").toLowerCase();


    function evalDirection(direction, entity) {
     
      const matched_policies = []; 
      
     
      const relevant = standardizedPolicies.filter(p => p.metadata?.namespace === targetNamespace);
      
      if (relevant.length === 0) {
       
        return { allowed: true, policies: [] }; 
      }
      
      return { allowed: false, policies: matched_policies };
    }

    const srcCheck = evalDirection('egress', expectation.source);
    const destCheck = evalDirection('ingress', expectation.destination);

    
    const isAllowed = srcCheck.allowed && destCheck.allowed;
    
    
    return {
      expectation: expectation,
      allowed: isAllowed,
      reason: isAllowed ? "allowed" : "denied",
      matched_policies: srcCheck.policies.concat(destCheck.policies) // Unsorted, duplicates allowed
    };
  });

  return {
    checks: results,
    exposure_matrix: [],
    namespace_summary: [],
    summary: {
      total_checks: results.length,
      passed_checks: 0 
    }
  };
}