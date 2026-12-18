--  SPDX-License-Identifier: Apache-2.0
package body Planner is

   --  The bodies are not in the order of the specification.
   procedure parallel (Item : in out Policy) is
   begin
      Item.Parallel := True;
   end Parallel;

   function Parallel (Workers : Integer; Limit : Integer) return Policy is
      Item : Policy := Parallel (Workers);
   begin
      if Item.Workers > Limit then
         Item.Workers := Limit;
      end if;
      return Item;
   end Parallel;

   function Parallel (Workers : Integer) return Policy is
   begin
      return (Workers => Workers, Parallel => Workers > 1);
   end PARALLEL;

   procedure Start (Parallel : Boolean; Workers : Integer := Max_Workers) is
      Item : Policy := Planner.Parallel (Workers, Limit => 4);
   begin
      if Parallel and then not Item.Parallel then
         Planner.Parallel (Item);
      end if;
   end Start;

   function Is_Parallel (Item : Policy) return Boolean is
   begin
      return Item.Parallel;
   end Is_Parallel;

   --  parallel do end Planner; function Parallel is
   procedure Finish is
      Text : constant String := "parallel do; end Planner; function Parallel is";
      Mark : constant Character := 'p';
      Total : Integer := 0;
   begin
      Parallel :
      for Index in Text'Range loop
         exit Parallel when Text (Index) /= Mark;
         Total := Total + 1;
      end loop Parallel;
      Block :
      declare
         Parallel : constant Integer := Total;
      begin
         Total := Parallel + 1;
      end Block;
   end Finish;

end Planner;
